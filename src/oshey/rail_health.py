"""Rail health threshold logic (step 4).

assess() classifies a bank code into one of three tiers based on its
recent payout outcomes:

- "healthy": proceeds normally, refund_policy snapshots to
  REFUND_POLICY_PLATFORM_ABSORBS_FEE.
- "degraded": still functioning, but below healthy thresholds -- proceeds
  only after explicit user acknowledgement (hard gate, no silent
  proceed), refund_policy snapshots to REFUND_POLICY_USER_ABSORBS_FEE.
- "unavailable": below a hard floor -- blocks entirely, no acknowledgement
  path, transaction goes straight to RAIL_UNAVAILABLE (a system-detected
  terminal state, distinct from user-initiated CANCELLED -- see step 2's
  state_machine.py module docstring).

The spec (step 4's step file) only names a single "healthy vs. degraded"
gate explicitly. Introducing a third "unavailable" tier, below degraded,
is this module's own design decision (documented here rather than left
implicit): a rail with a near-zero success rate isn't "proceed with a
warning" material -- it's "don't let money move on this rail at all."
Degraded is for "working, but worse than usual"; unavailable is for
"not meaningfully working." The threshold values below are separate,
independently tunable config keys for exactly this reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from oshey.config import get_settings
from oshey.models.rail_health import RailHealthSample

RailHealthStatus = Literal["healthy", "degraded", "unavailable"]

REFUND_POLICY_PLATFORM_ABSORBS_FEE = "platform_absorbs_fee"
REFUND_POLICY_USER_ABSORBS_FEE = "user_absorbs_fee"


@dataclass
class RailHealthResult:
    status: RailHealthStatus
    reason: str
    sample_size: int
    success_rate: float | None
    p95_latency_ms: float | None
    cold_start: bool


def _percentile(sorted_values: list[int], pct: float) -> float:
    """Nearest-rank percentile over an already-sorted list. pct in (0, 100]."""
    if not sorted_values:
        return 0.0
    idx = max(0, ceil(pct / 100 * len(sorted_values)) - 1)
    idx = min(idx, len(sorted_values) - 1)
    return float(sorted_values[idx])


def record_payout_outcome(
    db: Session, bank_code: str, success: bool, latency_ms: int
) -> RailHealthSample:
    """Record one payout outcome. Called by step 8's payout webhook handler
    once real payouts exist; tests call it directly to seed fixtures.
    """
    sample = RailHealthSample(bank_code=bank_code, success=success, latency_ms=latency_ms)
    db.add(sample)
    db.flush()
    return sample


def assess(db: Session, bank_code: str) -> RailHealthResult:
    """Assess `bank_code`'s rail health from its most recent samples.

    Cold start (fewer than settings.rail_health_cold_start_min_samples
    samples exist for this bank_code) is treated as healthy -- per step 4's
    explicit instruction, so the gate doesn't block every transaction
    before any real volume has flowed for a given bank.
    """
    settings = get_settings()

    stmt = (
        select(RailHealthSample)
        .where(RailHealthSample.bank_code == bank_code)
        .order_by(RailHealthSample.created_at.desc())
        .limit(settings.rail_health_window_size)
    )
    samples = list(db.execute(stmt).scalars())
    n = len(samples)

    if n < settings.rail_health_cold_start_min_samples:
        return RailHealthResult(
            status="healthy",
            reason=(
                f"cold start: only {n} sample(s) for bank code '{bank_code}' "
                f"(need {settings.rail_health_cold_start_min_samples}) -- treated as healthy"
            ),
            sample_size=n,
            success_rate=None,
            p95_latency_ms=None,
            cold_start=True,
        )

    successes = sum(1 for s in samples if s.success)
    success_rate = successes / n
    latencies = sorted(s.latency_ms for s in samples)
    p95 = _percentile(latencies, 95)

    if success_rate < settings.rail_health_unavailable_success_rate_floor:
        return RailHealthResult(
            status="unavailable",
            reason=(
                f"success rate {success_rate:.1%} over last {n} payouts is below the "
                f"unavailable floor {settings.rail_health_unavailable_success_rate_floor:.1%}"
            ),
            sample_size=n,
            success_rate=success_rate,
            p95_latency_ms=p95,
            cold_start=False,
        )

    if (
        success_rate < settings.rail_health_min_success_rate
        or p95 > settings.rail_health_max_p95_latency_ms
    ):
        return RailHealthResult(
            status="degraded",
            reason=(
                f"success rate {success_rate:.1%} / p95 latency {p95:.0f}ms over last {n} "
                f"payouts is below healthy thresholds "
                f"({settings.rail_health_min_success_rate:.1%} / "
                f"{settings.rail_health_max_p95_latency_ms}ms)"
            ),
            sample_size=n,
            success_rate=success_rate,
            p95_latency_ms=p95,
            cold_start=False,
        )

    return RailHealthResult(
        status="healthy",
        reason=f"success rate {success_rate:.1%} / p95 latency {p95:.0f}ms over last {n} payouts",
        sample_size=n,
        success_rate=success_rate,
        p95_latency_ms=p95,
        cold_start=False,
    )
