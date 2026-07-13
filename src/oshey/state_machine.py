"""Transaction state machine -- explicit transition table + stubbed external calls.

Real integrations (recipient verification, rail health, swap execution,
fiat payout) land in steps 3, 4, 7, and 8. This module only enforces legal
transitions and provides configurable success/fail stub functions for those
four external decision points, so the state machine's own branching logic
can be fully unit-tested now, independent of anything external.

Design notes / assumptions made where the spec's section 6 didn't fully
pin down a branch (flagged here rather than silently guessed):
- RAIL_HEALTH_CHECK failing routes to RAIL_UNAVAILABLE, a distinct terminal
  state from CANCELLED. CANCELLED is reserved for user-initiated exits
  (legal from every pre-swap state); RAIL_UNAVAILABLE is system-detected
  and never set by a user action. Keeping them separate matters for
  reporting/step 10's transparency layer -- "the rail was down" and "the
  user changed their mind" are different events with different follow-up
  actions (e.g. retry-when-healthy vs. just closing the transaction out).
- PAYOUT_FAILED is reachable from both FIAT_PAYOUT_INITIATED and
  PAYOUT_PENDING (a payout can fail either before or after the partner
  acknowledges it); run_happy_path only exercises the PAYOUT_PENDING path,
  but both edges are in TRANSITIONS and independently testable via
  transition() directly.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from oshey.models.transaction import Transaction, TransactionStatus
from oshey.models.transition_log import TransitionLog

Status = TransactionStatus


class IllegalTransitionError(Exception):
    """Raised when a transition isn't in TRANSITIONS[from_status]. Nothing is written."""

    def __init__(self, from_status: Status, to_status: Status):
        self.from_status = from_status
        self.to_status = to_status
        super().__init__(f"Illegal transition: {from_status.value} -> {to_status.value}")


class RefundPolicyAlreadySetError(Exception):
    """Raised by set_refund_policy_once() if refund_policy is already set.

    Enforces spec section 6's "locked at initiation and never changes
    mid-transaction" rule at the point of assignment, not just by convention.
    """

    def __init__(self, current: str, attempted: str):
        self.current = current
        self.attempted = attempted
        super().__init__(
            f"refund_policy already set to {current!r}; cannot overwrite with {attempted!r}"
        )


# from_state -> frozenset of legal to_states. An empty set marks a terminal state.
TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.INITIATED: frozenset({Status.RECIPIENT_VERIFICATION, Status.CANCELLED}),
    Status.RECIPIENT_VERIFICATION: frozenset(
        {Status.RAIL_HEALTH_CHECK, Status.VERIFICATION_FAILED, Status.CANCELLED}
    ),
    Status.RAIL_HEALTH_CHECK: frozenset(
        {Status.QUOTE_LOCKED, Status.RAIL_UNAVAILABLE, Status.CANCELLED}
    ),
    Status.QUOTE_LOCKED: frozenset({Status.USER_CONFIRMED, Status.CANCELLED}),
    Status.USER_CONFIRMED: frozenset({Status.SWAP_EXECUTING, Status.CANCELLED}),
    Status.SWAP_EXECUTING: frozenset({Status.ESCROW_HELD, Status.SWAP_FAILED}),
    Status.ESCROW_HELD: frozenset({Status.FIAT_PAYOUT_INITIATED}),
    Status.FIAT_PAYOUT_INITIATED: frozenset({Status.PAYOUT_PENDING, Status.PAYOUT_FAILED}),
    Status.PAYOUT_PENDING: frozenset({Status.PAYOUT_CONFIRMED, Status.PAYOUT_FAILED}),
    Status.PAYOUT_CONFIRMED: frozenset({Status.ESCROW_RELEASED}),
    Status.ESCROW_RELEASED: frozenset({Status.COMPLETED}),
    Status.PAYOUT_FAILED: frozenset({Status.REFUND_INITIATED}),
    Status.REFUND_INITIATED: frozenset({Status.REFUNDED}),
    # Terminal states -- no legal outgoing transitions.
    Status.COMPLETED: frozenset(),
    Status.VERIFICATION_FAILED: frozenset(),
    Status.CANCELLED: frozenset(),
    Status.RAIL_UNAVAILABLE: frozenset(),
    Status.SWAP_FAILED: frozenset(),
    Status.REFUNDED: frozenset(),
}

TERMINAL_STATES: frozenset[Status] = frozenset(
    status for status, targets in TRANSITIONS.items() if not targets
)


def transition(
    db: Session,
    txn: Transaction,
    to_status: Status,
    reason: str | None = None,
) -> Transaction:
    """Move `txn` to `to_status` if legal; writes exactly one transition_log row.

    Raises IllegalTransitionError, and writes nothing, if `to_status` isn't
    in TRANSITIONS[txn.status] (including attempts to leave a terminal state).
    """
    from_status = txn.status
    allowed = TRANSITIONS.get(from_status, frozenset())
    if to_status not in allowed:
        raise IllegalTransitionError(from_status, to_status)

    txn.status = to_status

    db.add(txn)
    db.add(
        TransitionLog(
            transaction_id=txn.id,
            from_status=from_status.value,
            to_status=to_status.value,
            reason=reason,
        )
    )
    db.flush()
    return txn


def set_refund_policy_once(txn: Transaction, policy: str) -> None:
    """Set txn.refund_policy exactly once. Never call this a second time on
    the same transaction -- raises RefundPolicyAlreadySetError instead of
    silently overwriting (spec section 6: locked at initiation, never
    changes mid-transaction).

    Step 4's rail-health gate is the real caller of this, once it knows
    whether the rail is healthy (platform_absorbs_fee) or degraded-and-
    acknowledged (user_absorbs_fee) -- see oshey.rail_health. Not tied to
    any particular transition; call it whenever the real value becomes
    known, then let TRANSITIONS carry the transaction the rest of the way.
    """
    if txn.refund_policy is not None:
        raise RefundPolicyAlreadySetError(txn.refund_policy, policy)
    txn.refund_policy = policy


# --- Stubbed external calls -------------------------------------------------
# Steps 3 (verification), 4 (rail health), 7 (swap), 8 (payout) replace these
# with real integrations, passed into run_happy_path (or called directly
# around transition()) with the same StepResult(ok, detail) contract.


@dataclass
class StepResult:
    ok: bool
    detail: str = ""


def stub_recipient_verification(txn: Transaction, *, succeed: bool = True) -> StepResult:
    return StepResult(ok=succeed, detail="stub: recipient verification")


def stub_rail_health_check(txn: Transaction, *, succeed: bool = True) -> StepResult:
    return StepResult(ok=succeed, detail="stub: rail health check")


def stub_swap_execution(txn: Transaction, *, succeed: bool = True) -> StepResult:
    return StepResult(ok=succeed, detail="stub: swap execution")


def stub_fiat_payout(txn: Transaction, *, succeed: bool = True) -> StepResult:
    return StepResult(ok=succeed, detail="stub: fiat payout")


def run_happy_path(
    db: Session,
    txn: Transaction,
    *,
    verification: Callable[[Transaction], StepResult] = stub_recipient_verification,
    rail_health: Callable[[Transaction], StepResult] = stub_rail_health_check,
    swap: Callable[[Transaction], StepResult] = stub_swap_execution,
    payout: Callable[[Transaction], StepResult] = stub_fiat_payout,
) -> Transaction:
    """Drive `txn` from INITIATED to COMPLETED, or the first terminal branch
    a failing step function routes it to. Each of the four callables is
    called at most once, at its corresponding decision point.

    Convenience for tests now; steps 3/4/7/8 can call this with their real
    integration functions substituted in once those exist, or call
    transition() directly for finer-grained control.
    """
    transition(db, txn, Status.RECIPIENT_VERIFICATION)

    result = verification(txn)
    if not result.ok:
        transition(db, txn, Status.VERIFICATION_FAILED, reason=result.detail)
        return txn

    transition(db, txn, Status.RAIL_HEALTH_CHECK)

    result = rail_health(txn)
    if not result.ok:
        transition(db, txn, Status.RAIL_UNAVAILABLE, reason=result.detail)
        return txn

    # Generic stub-driven path has no real health signal to size a policy
    # from -- "standard" stands in for whatever oshey.rail_health.assess()
    # would have snapshotted for a real healthy/degraded outcome.
    set_refund_policy_once(txn, "standard")
    transition(db, txn, Status.QUOTE_LOCKED)
    transition(db, txn, Status.USER_CONFIRMED)
    transition(db, txn, Status.SWAP_EXECUTING)

    result = swap(txn)
    if not result.ok:
        transition(db, txn, Status.SWAP_FAILED, reason=result.detail)
        return txn

    transition(db, txn, Status.ESCROW_HELD)
    transition(db, txn, Status.FIAT_PAYOUT_INITIATED)
    transition(db, txn, Status.PAYOUT_PENDING)

    result = payout(txn)
    if not result.ok:
        transition(db, txn, Status.PAYOUT_FAILED, reason=result.detail)
        transition(db, txn, Status.REFUND_INITIATED)
        transition(db, txn, Status.REFUNDED)
        return txn

    transition(db, txn, Status.PAYOUT_CONFIRMED)
    transition(db, txn, Status.ESCROW_RELEASED)
    transition(db, txn, Status.COMPLETED)
    return txn
