# Step 12 — Zero-Downtime Deployment & Graceful Upgrades

## What to build
Application-level groundwork so a server restart, code deploy, or dependency
upgrade never interrupts an in-flight user request or corrupts transaction
state -- regardless of hosting platform. Platform (Render/Vercel like
Piwork, a VPS, Docker, something else) is not decided yet as of this
writing; this step covers what's within the app's own control. Platform-
specific mechanics (rolling vs. blue-green deploys, load balancer health
checks) get filled in once that decision is made -- noted below where they
apply, not guessed at here.

## New commands or APIs
- None new. This step hardens what `/health` and the state machine already
  provide.
- Possible: split `/health` into `/health/live` (process is up) vs.
  `/health/ready` (process is up AND able to serve, e.g. DB reachable) if
  the eventual platform's load balancer/process manager distinguishes them.
  Not needed until a platform is chosen.

## Files to touch
- `src/oshey/main.py` -- readiness/liveness split (if needed), any
  app-level shutdown hooks
- Deployment config (TBD once platform is chosen) -- ASGI server startup
  flags for graceful shutdown (uvicorn/hypercorn `--timeout-graceful-
  shutdown` or equivalent), process manager SIGTERM handling
- `docs/deployment.md` (new) -- the migration discipline note from this
  step's implementation detail, so it survives between sessions
  independent of when deployment actually gets built

## Implementation detail
Four things make "upgrade with a seamless user experience" possible. Most
of this is either already true or close to it -- captured here so it's a
deliberate property of the design, not an accident that could regress.

1. **Stateless request handling (already true).** No in-memory session or
   per-request state anywhere in the app -- everything that matters lives
   in the DB (`Transaction`, `TransitionLog`, `RailHealthSample`). Any
   process instance can serve any request, and a mid-flight restart can't
   lose anything the client hasn't already been told about, because
   nothing exists only in process memory. Keep this true as new steps land
   -- the first module that caches per-request state in a global or
   module-level variable breaks it.

2. **Graceful shutdown.** The ASGI server must catch SIGTERM, stop
   accepting new connections, and let in-flight requests finish within a
   bounded timeout before the process actually exits. This is a startup
   flag on uvicorn/hypercorn, not application code -- but it needs to be
   set explicitly wherever the process is launched (a plain `uvicorn
   main:app` with no flags does NOT drain by default). Verify locally once
   set: send a slow request, SIGTERM the process, confirm the request
   completes rather than getting cut off.

3. **Idempotent, resumable operations.** A request cut off mid-flight
   (client retry, load balancer retry during a deploy) must be safe to
   retry without double-applying anything. `state_machine.transition()`
   already refuses illegal transitions rather than double-applying them --
   that covers the state machine itself. The remaining piece is on real
   external calls as they land: step 3's Name Enquiry, step 7's swap, step
   8's payout each need their own idempotency key / dedupe check before
   calling out -- same pattern Piwork already uses for its A2U payouts
   (idempotency guard on payout creation, per that project's own BUG-100/
   101 fix). Flag this explicitly in each of those steps' own step files
   when they're written, don't rely on remembering it from here.

4. **Backward-compatible schema migrations.** Once Oshey moves off
   `environment=private`'s disposable sqlite to a real deployed Postgres
   (per `config.py`'s own environment tiers), any DB migration deployed
   alongside new code must be additive-only in that same deploy (new
   nullable column, new table -- never a rename or drop) so that whichever
   old process instances are still draining in-flight requests during a
   rolling deploy, and the new instances already started, can both run
   correctly against the identical schema at the same moment. Drop/rename
   happens in a later, separate deploy, only once nothing in the running
   code references the old shape anymore. No migration tool is wired in
   yet (noted as a known gap in step 4's session notes) -- this discipline
   applies from whichever migration tool step 12 or a later step
   eventually adopts (Alembic is the obvious default for SQLAlchemy).

## Done criteria
- `docs/deployment.md` exists with the migration-discipline note above,
  written in a form a future session can follow without re-deriving it.
- Graceful shutdown verified locally (slow request + SIGTERM = request
  completes, not cut off) once a concrete ASGI server startup command
  exists for this project.
- No per-request or per-session state introduced anywhere in the codebase
  that would break statelessness -- spot-check whenever a new module adds
  module-level mutable state.
- Idempotency requirement explicitly carried into steps 3, 7, and 8's own
  step files before those steps are implemented, not left implicit here.
- Platform-specific deploy mechanics (rolling vs. blue-green, health check
  wiring) filled in once a hosting platform is chosen -- this step's own
  scope may split at that point rather than trying to guess it now.
