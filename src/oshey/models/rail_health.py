"""Per-bank-code payout outcome samples, feeding the rail health gate (step 4).

The rolling window used by oshey.rail_health.assess() is the last N samples
per bank_code (a fixed sample count, not a time window) -- rows are never
pruned at this step. That's an accepted scope limit: a very low-volume bank
code could keep old samples relevant for a long time, but pruning needs a
real cleanup story (or a time-window redesign) that doesn't matter until
step 8 produces real payout volume to observe. Revisit then if it does.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from oshey.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RailHealthSample(Base):
    __tablename__ = "rail_health_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    bank_code: Mapped[str] = mapped_column(String(32), index=True)
    success: Mapped[bool] = mapped_column(Boolean)
    latency_ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, index=True
    )
