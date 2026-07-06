# Step 11 — Plain-Language Error States

## What to build
User-facing translation layer over the terminal/error states already
defined by the state machine (`VERIFICATION_FAILED`, `SWAP_FAILED`,
`PAYOUT_FAILED`, `CANCELLED`) — cheap to build, high trust impact, per
prior discussion.

## New commands or APIs
- No new routes — this augments existing transaction-status responses
  (from step 2 and step 10) with a plain-language message field

## Files to touch
- `src/oshey/error_copy.py` — a single mapping: internal terminal
  state/reason code → user-facing message
- Wire into `GET /transactions/{id}` (step 2) and the transparency view
  (step 10) so every terminal state carries a plain message alongside the
  raw status
- `tests/test_error_copy.py`

## Implementation detail
- One message per terminal state/reason, data-driven (dict/config), not
  scattered inline strings across routes — keeps copy easy to revise
  without touching logic.
- Distinguish reason codes within a state where it matters for the user
  (e.g. `SWAP_FAILED` due to slippage-exceeded vs. `SWAP_FAILED` due to a
  provider outage may warrant different copy) — check step 7's
  `SwapResult` for whatever reason codes it already produces before
  inventing new ones.
- No new failure modes should be introduced at this step — this is purely
  a presentation layer over states/reasons already modeled in earlier steps.

## Done criteria
- Every terminal state defined in step 2 has a corresponding plain-language
  message, verified by a test that walks the full state enum and asserts
  no state is missing a mapping.
