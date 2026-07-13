"""Tests for the transaction state machine (step 2)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from oshey.models.transaction import Transaction
from oshey.models.transaction import TransactionStatus as Status
from oshey.models.transition_log import TransitionLog
from oshey.state_machine import (
    TERMINAL_STATES,
    TRANSITIONS,
    IllegalTransitionError,
    RefundPolicyAlreadySetError,
    StepResult,
    run_happy_path,
    set_refund_policy_once,
    transition,
)


def _new_txn() -> Transaction:
    return Transaction(
        sender_ref="sender-1",
        recipient_ref="recipient-1",
        recipient_bank_code="044",
        amount=Decimal("100.00000000"),
        source_currency="PI",
        target_currency="NGN",
    )


def _logs(db_session, txn: Transaction) -> list[TransitionLog]:
    return (
        db_session.query(TransitionLog)
        .filter(TransitionLog.transaction_id == txn.id)
        .order_by(TransitionLog.created_at)
        .all()
    )


class TestHappyPath:
    def test_full_happy_path_reaches_completed(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(db_session, txn)

        assert txn.status == Status.COMPLETED
        assert txn.status in TERMINAL_STATES

    def test_happy_path_produces_one_log_row_per_transition(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(db_session, txn)

        logs = _logs(db_session, txn)
        # INITIATED -> RECIPIENT_VERIFICATION -> RAIL_HEALTH_CHECK ->
        # QUOTE_LOCKED -> USER_CONFIRMED -> SWAP_EXECUTING -> ESCROW_HELD ->
        # FIAT_PAYOUT_INITIATED -> PAYOUT_PENDING -> PAYOUT_CONFIRMED ->
        # ESCROW_RELEASED -> COMPLETED = 11 transitions.
        assert len(logs) == 11
        assert logs[0].from_status == Status.INITIATED.value
        assert logs[0].to_status == Status.RECIPIENT_VERIFICATION.value
        assert logs[-1].to_status == Status.COMPLETED.value

    def test_refund_policy_set_once_and_never_mutated_after(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()
        assert txn.refund_policy is None

        transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
        transition(db_session, txn, Status.RAIL_HEALTH_CHECK)
        # Not set yet -- step 4's rail-health gate determines the real
        # value once it knows the outcome (see oshey.rail_health.assess).
        assert txn.refund_policy is None

        set_refund_policy_once(txn, "platform_absorbs_fee")
        assert txn.refund_policy == "platform_absorbs_fee"

        with pytest.raises(RefundPolicyAlreadySetError):
            set_refund_policy_once(txn, "user_absorbs_fee")
        assert txn.refund_policy == "platform_absorbs_fee"

        transition(db_session, txn, Status.QUOTE_LOCKED)
        for target in (
            Status.USER_CONFIRMED,
            Status.SWAP_EXECUTING,
            Status.ESCROW_HELD,
        ):
            transition(db_session, txn, target)
            assert txn.refund_policy == "platform_absorbs_fee"


class TestTerminalBranches:
    def test_verification_failed_branch(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(
            db_session,
            txn,
            verification=lambda t: StepResult(ok=False, detail="id mismatch"),
        )

        assert txn.status == Status.VERIFICATION_FAILED
        assert txn.status in TERMINAL_STATES
        assert len(_logs(db_session, txn)) == 2

    def test_rail_unavailable_branch_is_distinct_from_user_cancellation(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(
            db_session,
            txn,
            rail_health=lambda t: StepResult(ok=False, detail="rail down"),
        )

        # A system-detected rail failure must land on its own terminal state,
        # never CANCELLED -- that state is reserved for user-initiated exits.
        assert txn.status == Status.RAIL_UNAVAILABLE
        assert txn.status != Status.CANCELLED
        assert txn.status in TERMINAL_STATES

        logs = _logs(db_session, txn)
        assert logs[-1].to_status == Status.RAIL_UNAVAILABLE.value
        assert logs[-1].reason == "rail down"

    def test_swap_failed_branch(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(
            db_session,
            txn,
            swap=lambda t: StepResult(ok=False, detail="swap slippage exceeded"),
        )

        assert txn.status == Status.SWAP_FAILED
        assert txn.status in TERMINAL_STATES

    def test_payout_failed_refunds_to_refunded(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        run_happy_path(
            db_session,
            txn,
            payout=lambda t: StepResult(ok=False, detail="payout partner rejected"),
        )

        assert txn.status == Status.REFUNDED
        assert txn.status in TERMINAL_STATES

        logs = _logs(db_session, txn)
        assert logs[-3].to_status == Status.PAYOUT_FAILED.value
        assert logs[-2].to_status == Status.REFUND_INITIATED.value
        assert logs[-1].to_status == Status.REFUNDED.value

    def test_payout_failed_reachable_directly_from_fiat_payout_initiated(self, db_session):
        # The other PAYOUT_FAILED edge -- not exercised by run_happy_path,
        # but must still be legal per TRANSITIONS (a payout can fail before
        # the partner ever acknowledges it, not just after).
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
        transition(db_session, txn, Status.RAIL_HEALTH_CHECK)
        transition(db_session, txn, Status.QUOTE_LOCKED)
        transition(db_session, txn, Status.USER_CONFIRMED)
        transition(db_session, txn, Status.SWAP_EXECUTING)
        transition(db_session, txn, Status.ESCROW_HELD)
        transition(db_session, txn, Status.FIAT_PAYOUT_INITIATED)
        transition(db_session, txn, Status.PAYOUT_FAILED, reason="partner rejected pre-ack")

        assert txn.status == Status.PAYOUT_FAILED


class TestUserCancellation:
    """CANCELLED is exclusively a user-initiated exit. It must never be the
    state a system/rail check lands a transaction in on its own -- see
    TestTerminalBranches.test_rail_unavailable_branch_is_distinct_from_user_cancellation
    for the failure-mode this guards against.
    """

    @pytest.mark.parametrize(
        "reach_state",
        [
            [],  # cancel straight from INITIATED
            [Status.RECIPIENT_VERIFICATION],
            [Status.RECIPIENT_VERIFICATION, Status.RAIL_HEALTH_CHECK],
            [Status.RECIPIENT_VERIFICATION, Status.RAIL_HEALTH_CHECK, Status.QUOTE_LOCKED],
            [
                Status.RECIPIENT_VERIFICATION,
                Status.RAIL_HEALTH_CHECK,
                Status.QUOTE_LOCKED,
                Status.USER_CONFIRMED,
            ],
        ],
        ids=["initiated", "verification", "rail_health", "quote_locked", "user_confirmed"],
    )
    def test_user_can_cancel_from_every_pre_swap_state(self, db_session, reach_state):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        for state in reach_state:
            transition(db_session, txn, state)

        transition(db_session, txn, Status.CANCELLED, reason="user requested cancellation")

        assert txn.status == Status.CANCELLED
        assert txn.status in TERMINAL_STATES
        assert _logs(db_session, txn)[-1].reason == "user requested cancellation"

    def test_cannot_cancel_once_swap_is_executing(self, db_session):
        # Once SWAP_EXECUTING is reached, assets are moving -- cancellation
        # is no longer a legal exit (matches TRANSITIONS: only ESCROW_HELD/
        # SWAP_FAILED are reachable from SWAP_EXECUTING).
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
        transition(db_session, txn, Status.RAIL_HEALTH_CHECK)
        transition(db_session, txn, Status.QUOTE_LOCKED)
        transition(db_session, txn, Status.USER_CONFIRMED)
        transition(db_session, txn, Status.SWAP_EXECUTING)

        with pytest.raises(IllegalTransitionError):
            transition(db_session, txn, Status.CANCELLED)


class TestIllegalTransitions:
    def test_illegal_transition_raises_and_writes_no_log(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        with pytest.raises(IllegalTransitionError):
            transition(db_session, txn, Status.COMPLETED)

        assert txn.status == Status.INITIATED
        assert len(_logs(db_session, txn)) == 0

    def test_cannot_transition_out_of_a_terminal_state(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()
        run_happy_path(db_session, txn, verification=lambda t: StepResult(ok=False))
        assert txn.status == Status.VERIFICATION_FAILED

        with pytest.raises(IllegalTransitionError):
            transition(db_session, txn, Status.CANCELLED)

    def test_illegal_transition_error_reports_from_and_to(self, db_session):
        txn = _new_txn()
        db_session.add(txn)
        db_session.flush()

        with pytest.raises(IllegalTransitionError) as exc_info:
            transition(db_session, txn, Status.PAYOUT_CONFIRMED)

        assert exc_info.value.from_status == Status.INITIATED
        assert exc_info.value.to_status == Status.PAYOUT_CONFIRMED

    @pytest.mark.parametrize("terminal", sorted(TERMINAL_STATES, key=lambda s: s.value))
    def test_every_terminal_state_has_no_legal_transitions(self, terminal):
        assert TRANSITIONS[terminal] == frozenset()
