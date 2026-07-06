# Step 1 — Project Scaffolding & Config

## What to build
Foundational app structure: settings/config loading, secrets handling, DB
connection setup, and app entrypoint — no business logic yet.

## New commands or APIs
- `GET /health` — basic liveness check (DB connectivity + app version)

## Files to touch
- `src/oshey/config.py` — `Settings` (pydantic-settings): DB URL, chain RPC
  URL, payout partner API keys/base URLs, environment name
  (private/beta/public per spec section 8)
- `src/oshey/db.py` — SQLAlchemy engine/session setup
- `src/oshey/main.py` — FastAPI app factory, `/health` route
- `.env.example` — documents required env vars (no real secrets committed)
- `tests/test_config.py`, `tests/test_health.py`

## Implementation detail
- Settings loaded via `pydantic-settings`, reading from `.env` (never
  committed — confirm `.gitignore` covers it).
- DB: Postgres in beta/public envs, sqlite acceptable for private-testing
  stage per spec section 8 (no real third-party money movement yet).
- No payout partner or chain client calls yet — just config plumbing so
  later steps can import `get_settings()`.

## Done criteria
- `uv run pytest` green, `GET /health` returns 200 with DB check passing.
- No hardcoded secrets/URLs anywhere outside `config.py`'s defaults.
