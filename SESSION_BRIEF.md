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

**Active step:** Step 2 — Transaction State Machine
Step file: `docs/development/roadmap/step-2-transaction-state-machine.md`
Status: **DONE**

**Last action (2026-07-13):** Step 2 implemented and verified, commit `a1f6e59`, pushed.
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
- **USDC-on-BNB-Chain native-vs-bridged decision still NOT confirmed** —
  searched past-session history this session, found no record of it
  actually being decided (only the "already decided outside this file"
  note carried forward from a prior update). Flagged back to Sensei
  directly rather than guessed. Still blocks Step 6 (escrow contract) and
  Step 7 (swap) from starting.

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
1. Sensei to confirm native vs. bridged USDC-on-BNB-Chain — genuinely
   unresolved, blocks Step 6 (escrow contract) and Step 7 (swap).
2. Move to Step 3 (recipient verification — the first real integration
   replacing `stub_recipient_verification`) once ready, or Step 4 (rail
   health) — read the relevant step file before starting either.
3. BUG-146 filed on the host tracker for the scaffold-template E741/
   `__dirname` issue — no longer needs tracking here.
