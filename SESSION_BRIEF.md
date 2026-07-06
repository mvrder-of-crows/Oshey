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
Status: **TODO — not started**

**Last action:** Project scaffolded via `mocdem create`. README.md written
(project overview, core flow, key design points, stack, status). Full
11-step roadmap written to `docs/development/roadmap/`: scaffolding/config,
transaction state machine, recipient verification, rail health check,
quote/fee engine, escrow smart contract, swap integration, payout
webhook/settlement, wallet custody flow, transparency layer, plain-language
error states. `fastapi[standard]` and `sqlalchemy` added as deps, `uv sync`
run clean.

**Next actions:**
1. Start Step 1 — read the step file, build `config.py`/`db.py`/`main.py`,
   `/health` route, tests.
2. Steps 2+ proceed in written order; note step 6 (escrow contract) and
   step 7 (swap) depend on the USDC-on-BNB-Chain decision already made
   outside this file — confirm native vs. bridged USDC before step 6.
