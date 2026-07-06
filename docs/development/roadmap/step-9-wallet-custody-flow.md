# Step 9 — Wallet & Custody Flow

## What to build
The backend touchpoints for the non-custodial wallet model in spec section
9. Most of this model is client-side/on-device by design (key generation,
local hashing, direct-channel device transfer) — this step covers only
what the backend legitimately needs to do.

## New commands or APIs
- `POST /devices/authorize-transfer` — old device authenticates and issues
  a short-lived, single-use transfer authorization token; backend never
  sees the key itself, only authorizes that a transfer may proceed
  (the key then moves device-to-device over a direct channel, never
  through this backend)
- `POST /devices/register` — new device registers itself as the active
  device for the account after completing the direct-channel transfer

## Files to touch
- `src/oshey/routes/devices.py`
- `src/oshey/models/device.py` — tracks which device is currently
  authorized per account, for the "old device must authenticate before a
  new device can receive the key" rule
- `tests/test_devices.py`

## Implementation detail
- Backend must never see, store, or relay the actual key or key hash at
  any point — its only role is (a) confirming the old device's identity
  before issuing a transfer authorization, and (b) recording which device
  is now the active one after transfer completes.
- No backend code path should exist that could carry key material, even
  transiently — this is a hard constraint from the spec ("never routed
  through the platform's backend, even transiently"), not just a
  preference; do not add a "just in case" relay endpoint.
- Lost-old-device path (manual key re-entry on new device) needs no new
  backend endpoint beyond normal app-access re-authentication — flag this
  explicitly if a route is proposed here, since the spec keeps this path
  entirely client-side.
- Transaction-signing security (fresh biometric/PIN at signing time) is a
  client-side concern; backend's role is simply refusing to accept a
  `lockWithPermit` signature that isn't fresh/valid — this should already
  be true by construction (the signature is what authorizes the on-chain
  transfer), not something the backend needs to separately enforce.

## Done criteria
- Test coverage confirms no endpoint or model field in this step can carry
  key material (a deliberate negative test, not just absence of a field).
- Old-device-must-authenticate-first rule enforced and tested.
