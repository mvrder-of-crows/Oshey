# Step 10 — Transparency Layer

## What to build
The user-facing view over data already being captured by steps 2, 5, 7,
and 8 — every state transition timestamped and visible, plus rate-lock
price, swap execution price, and rail health status at initiation, all
logged and viewable (spec section 6's "parallel" transparency layer).

## New commands or APIs
- `GET /transactions/{id}/history` — full timestamped transition log
  (from step 2's transition_log table) in user-facing form
- `GET /transactions/{id}/transparency` — rate-lock price (step 5),
  swap execution price (step 7), rail health status at initiation (step 4),
  assembled into one view

## Files to touch
- `src/oshey/routes/transparency.py`
- `src/oshey/serializers/transparency.py` — assembles the cross-step data
  into a single response shape
- `tests/test_transparency.py`

## Implementation detail
- This step should require no new data capture if steps 2/4/5/7 were built
  as specified (transition_log, refund_policy snapshot, rate-lock price,
  swap execution price were all called out as required fields in those
  steps) — if any are missing, that's a gap in an earlier step, not
  something to patch around here.
- Read-only surface — this step must not introduce any new mutation path.

## Done criteria
- A completed transaction's full history (every transition timestamp,
  rate-lock price, execution price, rail health status at initiation) is
  retrievable via one call, verified end-to-end by test.
