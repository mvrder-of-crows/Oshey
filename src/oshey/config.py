"""Application settings, loaded from environment variables / .env.

No secrets are hardcoded here — only field declarations and safe local
defaults (e.g. sqlite for private-testing). Real values are supplied via
a local .env file (gitignored) or real environment variables in
beta/public deployments.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["private", "beta", "public"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    environment: Environment = "private"
    app_version: str = "0.1.0"

    # --- Database ---
    # sqlite is acceptable for private-testing (spec: no real third-party
    # money movement yet). beta/public deployments must set a real
    # Postgres DATABASE_URL via env/.env.
    database_url: str = "sqlite:///./oshey_dev.db"

    # --- Chain (BNB Chain) ---
    chain_rpc_url: str = ""

    # --- Payout partner (Flutterwave or Paystack) ---
    payout_partner: str = ""
    payout_partner_base_url: str = ""
    payout_partner_api_key: str = ""

    # --- Rail health gate (step 4) ---
    # Rolling window is a fixed sample count per bank_code, not a time
    # window -- see oshey.rail_health.assess()'s docstring for why.
    rail_health_window_size: int = 100
    rail_health_cold_start_min_samples: int = 10
    rail_health_min_success_rate: float = 0.95
    rail_health_unavailable_success_rate_floor: float = 0.50
    rail_health_max_p95_latency_ms: int = 15000

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Cached Settings singleton — import and call this, don't instantiate Settings directly."""
    return Settings()
