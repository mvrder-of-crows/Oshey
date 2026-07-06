# Step 7 — Swap Integration (BTC ↔ Stablecoin)

## What to build
Real crypto→stablecoin swap execution (replacing step 2's `SWAP_EXECUTING`
stub) and the reverse stablecoin→crypto refund swap from spec section 2.

## New commands or APIs
- Internal only: `execute_swap(from_asset, to_asset, amount) -> SwapResult`
  — called by the state machine, not exposed directly as a user-facing route
- `GET /transactions/{id}/swap-details` — swap execution price, for the
  transparency layer (step 10)

## Files to touch
- `src/oshey/integrations/swap/base.py` — `SwapProvider` protocol
- `src/oshey/integrations/swap/<provider>.py` — concrete DEX/aggregator
  adapter, outputting USDC on BNB Chain (must match step 6's stablecoin
  choice exactly — a swap that outputs the wrong chain/asset breaks the
  escrow lock)
- `src/oshey/routes/swap.py`
- `tests/integrations/test_swap.py` (mocked)

## Implementation detail
- On send: BTC → USDC swap; user already approved the stablecoin-
  equivalent amount at step 5's quote stage, so this step executes at (or
  very close to) that quoted rate — slippage handling/tolerance needs an
  explicit bound (reject/retry if execution price deviates beyond X% from
  quote).
- On failure: `SWAP_FAILED`, terminal, safe rollback, no crypto deducted
  (state machine already models this — this step wires the real failure
  path).
- On refund (triggered from step 8's failed-payout path): stablecoin →
  crypto swap at current rate; user refunded in BTC at refund-time rate,
  which may differ from original send rate (disclosed upfront per spec).
  Refund swap fee absorbed by platform unless the locked refund_policy
  (from step 4) says otherwise.
- Confirm swap venue/liquidity source actually supports outputting USDC
  (not USDT) on BNB Chain before integrating — a dependency flagged in
  prior discussion, not yet verified.

## Done criteria
- Both swap directions tested against a mocked provider, including a
  slippage-exceeds-tolerance failure path.
- Refund swap fee correctly follows the snapshotted refund_policy from the
  transaction record, verified by test for both policy values.
