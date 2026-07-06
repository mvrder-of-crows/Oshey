# Step 8 — Fiat Payout & Webhook-Driven Settlement

## What to build
Real fiat payout initiation via the payout partner, and the webhook
handler that triggers on-chain release/refund based on payout outcome —
this is the open item flagged in spec section 11 ("how the backend's
release/refund calls get triggered from the fiat payout webhook").

## New commands or APIs
- `POST /transactions/{id}/initiate-payout` — calls payout partner, enters
  `FIAT_PAYOUT_INITIATED` → `PAYOUT_PENDING`
- `POST /webhooks/payout-partner` — receives payout partner's async
  outcome callback (must verify webhook signature/auth per partner's docs)
- Internal: on confirmed → call contract `release()`, on failed → call
  contract `refund()` (via step 6's registry to route to the right
  contract version) and transition into step 7's refund swap path

## Files to touch
- `src/oshey/integrations/payout_partner/base.py` — extend with
  `initiate_payout(...)` (adapter interface from step 3 grows here)
- `src/oshey/routes/webhooks.py`
- `src/oshey/settlement.py` — the actual release/refund trigger logic,
  calling into step 6's contract registry + step 7's refund swap
- `tests/test_webhooks.py`, `tests/test_settlement.py`

## Implementation detail
- At 30 seconds without confirmation, UI flips to "pending" (non-blocking)
  per spec section 6 — this is a frontend/status concern, but the backend
  must expose enough state (elapsed time since `FIAT_PAYOUT_INITIATED`)
  for a client to implement it; no backend timer needs to fire anything
  at 30s itself.
- Webhook must be idempotent — partner webhooks can retry/duplicate;
  duplicate delivery for an already-settled transaction must be a safe
  no-op, not a duplicate on-chain call.
- Webhook handler is also what feeds step 4's rail health rolling stats
  (`record_payout_outcome`) — wire that call here, this is the first real
  producer of that data.
- Multisig signer executes the actual `release`/`refund` calls — this step
  builds the trigger/decision logic; the multisig signing flow itself
  (whether automated via a signer service or requiring manual co-sign) is
  a design decision to confirm before building, since it affects whether
  settlement can be fully automated or needs a human-in-the-loop step.

## Done criteria
- Webhook idempotency verified by test (duplicate delivery → single
  on-chain effect).
- Confirmed-payout path calls `release()` on the correct contract version
  for the txId; failed-payout path calls `refund()` and hands off to
  step 7's refund swap — both verified by test against a mocked contract
  registry.
- Rail health stats update verified as a side effect of webhook handling.
