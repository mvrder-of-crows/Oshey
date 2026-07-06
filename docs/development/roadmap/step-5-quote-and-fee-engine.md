# Step 5 — Quote & Fee Engine

## What to build
Crypto→stablecoin quoting and the fee structure from spec section 3:
tiered-by-size, bundled display with a breakdown toggle, and a fee floor.

## New commands or APIs
- `POST /transactions/{id}/quote` — returns crypto amount, stablecoin
  equivalent, bundled fee, and (on request) the fee breakdown; produces
  the `QUOTE_LOCKED` state per spec section 6
- `GET /transactions/{id}/quote/breakdown` — the 3-component breakdown
  (swap fees + platform margin, per the toggle)

## Files to touch
- `src/oshey/quoting.py` — BTC→stablecoin rate lookup (via whatever swap
  venue/aggregator is chosen in step 7 — stub the price source here if
  step 7 isn't built yet, but keep the interface real)
- `src/oshey/fees.py` — tiered fee schedule, fee floor logic
- `src/oshey/routes/quote.py`
- `tests/test_fees.py`, `tests/test_quoting.py`

## Implementation detail
- Fee tiers, thresholds, and percentages are an open item per spec section
  11 — implement the tier mechanism as data-driven config (list of
  (min_amount, max_amount, fee_pct) tuples), not hardcoded branches, so
  real numbers can be dropped in later without a code change.
- Fee floor: margin must never go negative during high network-fee
  periods — compute `max(tiered_fee, floor)`, floor also config-driven.
- User is shown and approves the stablecoin-equivalent amount before
  anything happens — this quote step is the approval point; state only
  advances to `QUOTE_LOCKED` after the quote is generated, and to
  `USER_CONFIRMED` on a separate explicit confirm call (do not conflate
  quoting and confirming into one call).
- Rate-lock price at `QUOTE_LOCKED` must be logged for the transparency
  layer (step 10) — this step should just make sure the locked price is
  stored on the transaction record, not yet build the viewer.

## Done criteria
- Fee floor verified to always win over a tiered fee below it, via test.
- Quote and confirm are separate, independently testable transitions.
- Breakdown toggle output sums to the bundled total, verified by test.
