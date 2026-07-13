# Deployment (draft — hosting platform not yet decided)

This note exists so the zero-downtime discipline below survives between
sessions, independent of when actual deployment work happens. See
`docs/development/roadmap/step-12-zero-downtime-deployment.md` for the
full step plan.

## The one rule that matters most: additive-first migrations

Once Oshey runs on a real deployed Postgres (not the disposable sqlite
`environment=private` uses), **never ship a schema change and the code
that depends on it in the same deploy if the change removes or renames
anything.**

During a rolling deploy, old and new process instances run against the
same database at the same moment — the old instance is draining its
last few in-flight requests while the new instance has already started.
If a migration drops a column the old code still reads, or renames one
the new code expects under the old name, whichever instance is still
running the old code breaks mid-request.

**Safe (do this):**
- Add a new nullable column, add a new table, add a new index.
- Deploy code that can read *either* the old or new shape (fall back to
  old field if new one is null).
- Once every instance is confirmed on the new code (next deploy), THEN
  drop/rename the old column in a separate, later deploy.

**Unsafe (don't do this):**
- Rename a column and deploy code that only knows the new name, in the
  same release.
- Drop a column the previous release's code still selects.
- Any migration that isn't backward-compatible with the code from one
  release ago.

## Other requirements (see step 12 for detail)

- **Stateless processes** — no per-request or per-session state in
  memory anywhere. Everything lives in the DB. Keep it that way.
- **Graceful shutdown** — the ASGI server must drain in-flight requests
  on SIGTERM before exiting, not cut them off. Requires an explicit
  startup flag once a concrete deploy command exists.
- **Idempotent external calls** — every real integration (recipient
  verification, swap, payout) needs its own idempotency key so a
  retried request during a deploy never double-executes. Piwork's A2U
  payout idempotency guard (BUG-100/101) is the reference pattern.

## Migration tooling

Not yet chosen. Alembic is the default expectation for a SQLAlchemy
project — revisit when step 12 (or whichever step first needs a real
migration) is picked up.
