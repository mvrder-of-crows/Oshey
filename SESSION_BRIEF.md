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

**Active step:** Step 1 — Project Scaffolding & Config
Step file: `docs/development/roadmap/step-1-project-scaffolding-and-config.md`
Status: **DONE**

**Last action (2026-07-08):** Step 1 implemented and verified.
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
1. Move to Step 2 (transaction state machine) — read its step file before
   starting.
2. Note step 6 (escrow contract) and step 7 (swap) depend on the
   USDC-on-BNB-Chain decision already made outside this file — confirm
   native vs. bridged USDC before step 6.
3. Optional cleanup (not blocking): consider filing a bug for the
   scaffold-template E741 lint issue in `devtools/bugs/cli.py` so it gets
   fixed once at the source instead of per-project.
