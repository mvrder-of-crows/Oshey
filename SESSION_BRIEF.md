# Oshey — SESSION_BRIEF
> Project-local state for Oshey. This file is scoped to THIS project only.
> If you are working inside Oshey, read and update THIS file for project-specific
> state — not the host MoC-DEM SESSION_BRIEF.md, which is for host-level/cross-project state only.
> Update the LIVE section after every completed step (file written + tests passing),
> not just at end of session.

---

## STATIC — What this project is

**Oshey**

_(Fill in: one or two sentences on what this project does.)_

**Twin project:** Oshey-mobile (`C:\MoC-DEM\Projects\Oshey-mobile`) — the mobile frontend for this backend.

**Orientation (read in this order):**
1. This file — current task and last known state
2. Active step file (see LIVE section below) — full detail for the current task only
3. `docs/development/roadmap/` — only the active step file, not the whole directory

**Project-local tooling:**
- Bug tracker: `bugs.json` + `src/devtools/bugs/` (CLI: `Oshey-bugs`)
- Heartbeat: `heartbeat.json` + `src/devtools/heartbeat/` (CLI: `Oshey-heartbeat`)
- A bug cannot be marked fixed without a passing test marked `@pytest.mark.bug("BUG-NNN")`

---

## LIVE — Current state (update this every session)

**Created:** 2026-07-06T14:09:25+00:00

**Active step:** Step 4 — Rail Health Check & Refund Policy Gate
Step file: `docs/development/roadmap/step-4-rail-health-check.md`
Status: **DONE**

**Last action (2026-07-13):** Step 4 implemented and verified, commit `e297b85`, pushed.
- `src/oshey/models/rail_health.py`: `RailHealthSample` (bank_code,
  success, latency_ms, created_at) — one row per payout outcome. Never
  pruned at this step (documented scope limit; revisit once step 8
  produces real volume).
- `src/oshey/rail_health.py`: `assess()` classifies a bank code as
  healthy/degraded/unavailable from its most recent
  `rail_health_window_size` samples. Cold start (fewer than
  `rail_health_cold_start_min_samples`) is treated as healthy per the
  step file's explicit instruction. **Own design decision, documented in
  the module docstring**: the step file only names a healthy/degraded
  gate — added a third "unavailable" tier below degraded, since a
  near-zero success rate isn't "proceed with a warning" material. All
  five thresholds are config keys, not hardcoded.
- `state_machine.py`: replaced step 2's refund_policy placeholder with
  `set_refund_policy_once()` — raises `RefundPolicyAlreadySetError` on a
  second call instead of relying on convention. Real snapshot values
  (`platform_absorbs_fee` / `user_absorbs_fee`) now come from the
  rail-health outcome.
- `routes/rail_health.py`: `POST /transactions/{id}/check-rail-health`
  and `POST /transactions/{id}/acknowledge-degraded-rail`. Degraded
  requires explicit confirmation (hard gate, no silent proceed);
  `confirm=false` routes to `CANCELLED` (genuine user-initiated exit);
  `acknowledge` re-assesses rather than trusting a stale client-cached
  verdict, so a rail that recovered or worsened since the check
  overrides the user's confirm value either direction.
- **Gap-fill also built this session**: `routes/transactions.py`
  (`POST`/`GET /transactions`) — step 2 named this API surface but never
  built it; steps 3 and 4 both assume a transaction already exists at a
  real id. `db.init_db()` (nothing previously created the schema at all).
- 30 new tests. Two real bugs caught while writing them (both fixed):
  (1) `assess()`'s window query orders by `created_at`, and a fast test
  loop hit real wall-clock resolution collisions — fixed by seeding
  explicit, strictly-increasing timestamps; same ambiguity risk flagged
  as a live consideration for a real payout burst, not just a test
  artifact. (2) FastAPI's `TestClient` runs requests in a worker thread;
  SQLAlchemy's default sqlite `:memory:` pooling gives each thread its
  own separate empty database — fixed with `poolclass=StaticPool`.
- Full suite: **58 passed** (30 new). ruff clean (only the pre-existing
  BUG-146 hit remains, unrelated).
- One DevMCP server hang mid-session (known BUG-103-class pattern) — no
  work lost, working tree verified intact and tests re-confirmed passing
  before committing once the server was back.

**Prior action (2026-07-13):** Step 2 implemented and verified, commit `a1f6e59`, pushed.
- `src/oshey/db.py`: added `Base` (SQLAlchemy 2.0 `DeclarativeBase`) for
  models to build on.
- `src/oshey/models/transaction.py` + `transition_log.py`: `Transaction`
  (id, sender/recipient refs, amount, status enum, refund_policy,
  timestamps) and `TransitionLog` (one row per transition).
- `src/oshey/state_machine.py`: explicit `from_state -> {to_states}`
  transition table matching spec section 6 exactly (happy path
  INITIATED→...→COMPLETED, plus VERIFICATION_FAILED/CANCELLED/SWAP_FAILED/
  PAYOUT_FAILED→REFUND_INITIATED→REFUNDED branches). `transition()`
  raises `IllegalTransitionError` (writing nothing) on an illegal attempt,
  writes exactly one `transition_log` row per legal one. `refund_policy`
  locks once at RAIL_HEALTH_CHECK, never mutated after — verified by test.
  The four external decision points (verification, rail health, swap,
  payout) are stubbed as configurable success/fail functions, wired
  through `run_happy_path()` so steps 3/4/7/8 can substitute real
  integrations in later without touching the state machine itself.
- Two design assumptions made where spec section 6 didn't fully pin down a
  branch (documented in state_machine.py's module docstring, not silently
  guessed): rail-health failure before quote-lock routes to CANCELLED
  (no dedicated failure state, since no money has moved yet); PAYOUT_FAILED
  is reachable from both FIAT_PAYOUT_INITIATED and PAYOUT_PENDING (both
  edges are in the transition table and independently tested, though
  `run_happy_path` only exercises the PAYOUT_PENDING one).
- 16 new tests (`tests/test_state_machine.py`) + `tests/conftest.py`
  (in-memory sqlite `db_session` fixture, isolated from the app's real
  file-backed engine). Full suite: **21 passed** (5 pre-existing + 16 new).
  `ruff check .`: clean on all new/touched `oshey` files — the one
  remaining lint hit is the pre-existing scaffold-template E741 in
  `src/devtools/bugs/cli.py`, unrelated to Step 2, filed as host **BUG-146**.
- Also salvaged genuinely-complete-but-uncommitted work found sitting in
  the working tree from a prior session: `devtools/bugs`'s `mark-fixed`/
  `reopen` commands + `needs_verification` status (mirrors the host
  tracker's own `reopen_bug`), `devtools/heartbeat`'s `end()` (writes an
  explicit `status="clean"` snapshot instead of a hard wipe, so
  `get_last_session`/`orient` can tell a clean close from an
  interruption), and `src/devtools/runner.json`. Committed together with
  Step 2 rather than left at risk.
- **USDC-on-BNB-Chain decision: RESOLVED (2026-07-13).** Verified against
  Circle's own supported-chains page (35 chains listed) and CCTP's chain
  list — BNB Chain is absent from both. Native Circle-issued USDC does not
  exist on BNB Chain; there is no real native-vs-bridged choice to make.
  **Decision: Binance-Peg USDC** (bridged, Binance-custodied) is what
  Step 6's escrow contract will build against — it's the only option.
  Risk note carried forward for step 6: this adds a Binance custody/bridge
  trust layer on top of Circle's reserve backing, not just issuer trust.
  No longer blocks Step 6/7.
- **Follow-up fix same session:** rail-health-check failure and user
  cancellation were conflated into a single CANCELLED terminal state.
  Split out `RAIL_UNAVAILABLE` as its own terminal state (system-detected,
  never user-set) — commit `e8d1f1c`, pushed. 7 new tests (user can cancel
  from every pre-swap state, cannot cancel once SWAP_EXECUTING has
  started, rail failure asserts `RAIL_UNAVAILABLE != CANCELLED`). Full
  suite: 28 passed.

**Prior action (2026-07-08):** Step 1 implemented and verified.
- Fixed two scaffold gaps discovered before starting: `pyproject.toml` was
  missing `[build-system]`/`[tool.hatch.build.targets.wheel]`/
  `[tool.pytest.ini_options]` (pythonpath, testpaths, bug marker) and
  `[project.scripts]` entries for `Oshey-bugs`/`Oshey-heartbeat` — brought
  in line with Companion, the BUG-65 reference implementation. Also added
  a missing `.gitignore` (`.venv/`, `__pycache__/`, `.env`, `*.db`, etc.).
  Removed the generic scaffold `src/main.py` boilerplate in favor of the
  real `src/oshey/` package.
- Built `src/oshey/config.py` (`Settings` via pydantic-settings —
  `environment: private|beta|public`, `database_url` default sqlite for
  private-testing, `chain_rpc_url`, `payout_partner*` fields, cached
  `get_settings()`), `src/oshey/db.py` (SQLAlchemy engine/session,
  `check_db_connection()`), `src/oshey/main.py` (FastAPI app factory,
  `GET /health` — returns status/version/environment/db_connected, 200 or
  503). Added `.env.example` documenting all env vars (no real secrets).
  `pydantic-settings` added as a dependency, `uv sync` clean.
- Tests: `tests/test_config.py` (4 tests: safe defaults, no hardcoded
  secrets, cached singleton, env-var override) + `tests/test_health.py`
  (1 test: `/health` returns 200 with `db_connected: true`). **5 passed.**
- `ruff check .`: clean on all new files. One pre-existing lint hit
  (E741 ambiguous variable name `l`) found in the scaffold-template
  `src/devtools/bugs/cli.py` — not touched, not part of Step 1's file
  list; likely worth filing as a template-wide bug against the BUG-65
  scaffold generator itself rather than patching per-project. Flagged to
  Sensei, not fixed.
- Checkpointed before starting (`git_checkpoint`, commit `eef8b5f`).

**Next actions:**
1. Step 3 (recipient verification — replaces `stub_recipient_verification`
   with a real NIBSS Name Enquiry call via Flutterwave/Paystack) is now
   the natural next step — read the step file first.
2. Step 8 (payout webhook) will be the first real caller of
   `rail_health.record_payout_outcome()` — currently only exercised by
   tests. Worth re-reading `rail_health.py`'s docstring notes on pruning
   and timestamp-ordering before wiring that in.
3. Step 6 (escrow contract) can proceed against Binance-Peg USDC — no
   longer blocked.
4. BUG-146 filed on the host tracker for the scaffold-template E741/
   `__dirname` issue — no longer needs tracking here.
