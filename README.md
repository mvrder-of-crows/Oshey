# Oshey

Crypto-to-fiat remittance platform. A sender pays out from their crypto balance;
the recipient receives fiat directly in their bank account with no crypto
wallet or account of their own.

## Core flow

Sender enters recipient details + amount → recipient identity is verified via
NIBSS Name Enquiry → sender's crypto is swapped into a stablecoin and locked
in on-chain escrow → fiat payout is initiated to the recipient's bank account
→ on confirmed payout, escrow is released; on failure, the stablecoin is
swapped back and refunded to the sender.

## Key design points

- **Volatility handling:** the platform only manages stablecoin↔fiat
  volatility, never BTC↔fiat directly. Users see and approve the
  stablecoin-equivalent amount before anything moves.
- **Escrow:** a non-upgradeable, versioned smart contract on BNB Chain
  (BEP-20), single-signature lock via EIP-2612 `permit()`, 3-signer multisig
  backend signer, and a user-claimable timeout escape hatch if neither
  release nor refund happens within 1 hour.
- **Recipient verification:** NIBSS Name Enquiry via a licensed payout
  partner (Flutterwave or Paystack) — account-number + bank-code lookup only,
  no BVN/OTP step, to keep the recipient experience frictionless.
- **Rail health & refund policy:** payout corridor health is checked before
  every transaction and snapshotted into the transaction record, determining
  upfront whether the platform or the user absorbs the refund swap fee if
  the transaction later fails.
- **Custody:** non-custodial. Keys are generated on-device and never touch
  platform servers; multi-device key transfer happens over a direct channel
  only (QR/Bluetooth/local handshake), never through the backend.
- **Regulatory posture:** operates as a pass-through user of a licensed
  partner's rails (Flutterwave/Paystack) during early stages, staying clear
  of running its own persistent wallet/deposit system, which would trigger
  a separate licensing requirement.

## Stack

- Backend: Python, FastAPI, SQLAlchemy
- Escrow contract: Solidity (BNB Chain, BEP-20 stablecoin — USDC)
- State machine: saga-style, with compensating actions (refund) and a
  durable, webhook-driven transition model

## Status

Pre-implementation. See `docs/development/roadmap/` for the build plan —
read only the active step file listed in `SESSION_BRIEF.md`, not the whole
directory.

## Project-local tooling

- Bug tracker: `bugs.json` + `src/devtools/bugs/` (CLI: `Oshey-bugs`)
- Heartbeat: `heartbeat.json` + `src/devtools/heartbeat/` (CLI: `Oshey-heartbeat`)
