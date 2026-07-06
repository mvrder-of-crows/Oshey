# Step 3 — Recipient Verification (NIBSS Name Enquiry)

## What to build
Real integration replacing step 2's verification stub: NIBSS Name Enquiry
via a payout partner API (Flutterwave or Paystack — final choice still an
open item per spec section 11; build against an adapter interface so the
partner choice is swappable).

## New commands or APIs
- `POST /transactions/{id}/verify-recipient` — takes account number + bank
  code, calls Name Enquiry, returns resolved account name for sender
  confirmation (does not itself move the state forward — confirmation is a
  separate explicit step, since the sender must see and confirm the name)
- `POST /transactions/{id}/confirm-recipient` — sender confirms the
  returned name matches; advances state machine

## Files to touch
- `src/oshey/integrations/payout_partner/base.py` — `PayoutPartner`
  protocol/ABC: `name_enquiry(account_number, bank_code) -> NameEnquiryResult`
- `src/oshey/integrations/payout_partner/flutterwave.py` and/or
  `paystack.py` — concrete adapter(s)
- `src/oshey/routes/verification.py`
- `tests/integrations/test_payout_partner.py` (mocked HTTP), `tests/test_verification_route.py`

## Implementation detail
- Adapter pattern from the start, even if only one partner is implemented
  first — spec section 11 flags partner choice as undecided, and section 8
  notes partner selection likely covers both payout + Name Enquiry in one
  decision, so the seam matters.
- Failure → `VERIFICATION_FAILED`, terminal, no funds moved (state machine
  already supports this from step 2 — this step just wires the real call).
- No BVN/OTP/iGree flow — Name Enquiry (account number + bank code) only,
  per spec's explicit scope decision.
- Mock the partner API in tests; do not hit a real sandbox in the test
  suite (real sandbox testing happens manually in the beta stage, per spec
  section 8's staged licensing plan).

## Done criteria
- Successful and failed Name Enquiry both tested against a mocked adapter.
- Sender must explicitly confirm the returned name before state advances
  past RECIPIENT_VERIFICATION — no auto-confirm path exists even on a match.
