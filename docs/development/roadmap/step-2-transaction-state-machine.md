# Step 2 — Transaction State Machine

## What to build
The core transaction state machine as a backend model, independent of any
external integration (verification, rail health, swap, payout are stubbed/
mocked at this step — real integrations land in steps 3, 4, 7, 8).

## New commands or APIs
- `POST /transactions` — create transaction (INITIATED)
- `GET /transactions/{id}` — full state + transition history
- Internal-only transition functions (not yet wired to real external calls)

## Files to touch
- `src/oshey/models/transaction.py` — SQLAlchemy model: id, sender, recipient
  details, amount, status enum, refund_policy, timestamps
- `src/oshey/state_machine.py` — the states and legal transitions from spec
  section 6, enforced (illegal transitions raise, not silently ignored)
- `src/oshey/models/transition_log.py` — one row per state transition,
  timestamped (feeds step 10's transparency layer)
- `tests/test_state_machine.py`

## Implementation detail
States (per spec section 6): INITIATED → RECIPIENT_VERIFICATION →
RAIL_HEALTH_CHECK → QUOTE_LOCKED → USER_CONFIRMED → SWAP_EXECUTING →
ESCROW_HELD → FIAT_PAYOUT_INITIATED → PAYOUT_PENDING → PAYOUT_CONFIRMED →
ESCROW_RELEASED → COMPLETED. Terminal branches: VERIFICATION_FAILED,
CANCELLED, SWAP_FAILED, and PAYOUT_FAILED → REFUND_INITIATED → REFUNDED.

- Model the state machine as an explicit transition table (from_state →
  allowed to_states), not scattered if/else — this is what steps 3/4/7/8
  will call into.
- `refund_policy` field set once at RAIL_HEALTH_CHECK and never mutated
  after (per spec: "locked at initiation and never changes mid-transaction").
- Every transition writes a `transition_log` row — this is required
  infrastructure for step 10, not optional at this step.
- Stub out the actual verification/rail-check/swap/payout calls as
  functions that always return a configurable success/fail for now, so the
  state machine's branching logic can be fully tested before real
  integrations exist.

## Done criteria
- Full happy path (INITIATED → COMPLETED) and all terminal failure branches
  covered by tests, using the stubbed external calls.
- Illegal transition attempts raise and are tested.
- Every transition produces exactly one transition_log row, verified by test.
