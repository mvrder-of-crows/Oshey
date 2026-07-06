# Step 6 — Escrow Smart Contract

## What to build
The Solidity escrow contract from spec section 10, plus deployment tooling
and the backend contract registry needed for non-upgradeable versioning.

## New commands or APIs
- Backend: `src/oshey/contract_registry.py` — `get_active_contract()` (for
  new locks) vs. `get_contract_for_txid(txid)` (for in-flight transactions
  still resolving under an older deployed version)
- No new HTTP routes at this step — this is contract + deployment + registry
  plumbing that step 7/8 will call into

## Files to touch
- `contracts/RemittanceEscrow.sol` — the contract from spec section 10,
  as-drafted (Pausable, ReentrancyGuard, Ownable, EIP-2612 permit-based
  single-sig lock, hardcoded release/refund destinations, 1-hour timeout
  escape hatch callable even while paused)
- `contracts/test/` — Foundry or Hardhat test suite (pick one, document
  choice in step file notes once decided)
- `scripts/deploy.py` or equivalent deploy script — deploys to BNB Chain
  testnet first, records deployed address + version in the registry
- `src/oshey/contract_registry.py`
- `tests/test_contract_registry.py` (Python-side registry logic only —
  Solidity tests live in `contracts/test/`)

## Implementation detail
- Use the contract exactly as drafted in the spec unless a security review
  finds an issue — do not casually modify escrow logic.
- Confirm the chosen stablecoin deployment supports EIP-2612 `permit()`
  before finalizing — per spec, canonical USDT often doesn't; USDC is the
  documented fallback. This decision should already be made (USDC on BNB
  Chain, per prior discussion) — this step is where that gets locked into
  the actual constructor args.
- Backend signer is a 3-signer Gnosis Safe multisig, not a single EOA —
  provision this before any mainnet deployment, testnet can use a simpler
  multisig or fewer signers for iteration speed.
- Contract `Ownable` owner must itself be a multisig (per the contract's
  own trailing note) — do not deploy with an EOA owner even on testnet if
  avoidable, to catch owner-related bugs early.
- Non-upgradeable, versioned deployment: each new deployment is a new
  contract address. The registry must resolve old in-flight `txId`s to the
  contract version that locked them, and new `lock()` calls to the current
  active version.
- Consider adding min/max transaction bounds to the contract at this step
  (per prior discussion) — size jointly with step 4's reserve-fund-sizing-
  adjacent work, not independently.

## Done criteria
- Full Solidity test suite green on a local fork.
- Testnet deployment successful; registry correctly serves both "active
  for new locks" and "resolve this old txId" queries, verified by test.
- Timeout escape hatch (`claimTimeout`) verified callable even while paused.
