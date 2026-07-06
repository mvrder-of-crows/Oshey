# Step 4 — Rail Health Check & Refund Policy Gate

## What to build
Real per-bank/per-corridor rail health tracking, replacing step 2's stub,
plus the healthy/degraded gate and refund-policy snapshot logic from spec
section 4. Build this with real rolling data from day one — a hardcoded
"always healthy" stub defeats the point of the gate (per prior discussion).

## New commands or APIs
- `POST /transactions/{id}/check-rail-health` — runs the check, returns
  healthy/degraded + reason
- `POST /transactions/{id}/acknowledge-degraded-rail` — required hard-gate
  confirmation when degraded, before the transaction can proceed
- Internal: `record_payout_outcome(bank_code, success: bool, latency_ms: int)`
  — called by step 8's payout webhook handler to feed the rolling data

## Files to touch
- `src/oshey/models/rail_health.py` — per-bank-code rolling stats (success
  rate + p50/p95 latency over a configurable window, e.g. last 100 payouts
  or last 24h — pick one and document the choice)
- `src/oshey/rail_health.py` — threshold logic: what counts as "degraded"
  (e.g. success rate below X% or p95 latency above Y — set initial
  thresholds as config, not hardcoded literals, since these will need
  tuning)
- `src/oshey/routes/rail_health.py`
- `tests/test_rail_health.py`

## Implementation detail
- On healthy → snapshot `refund_policy = platform_absorbs_fee`.
- On degraded → explicit warning shown to user, must actively confirm
  (hard gate, no silent proceed) → snapshot `refund_policy = user_absorbs_fee`.
- User declines on degraded → `CANCELLED` (terminal).
- Policy snapshot is a one-time write at this step — step 2 already
  guarantees it's never mutated afterward; this step just supplies the
  real value instead of the stub's fixed value.
- No real payout data exists yet at this step (step 8 produces it) — seed
  the rolling-stats model with a reasonable default/cold-start behavior
  (e.g. treat unknown bank codes as healthy until N data points exist) so
  the gate doesn't block every transaction before any real volume flows.

## Done criteria
- Threshold logic covered by tests for both sides of the boundary.
- Cold-start behavior (no data yet for a bank code) tested explicitly.
- Refund policy snapshot verified immutable after being set, via test.
