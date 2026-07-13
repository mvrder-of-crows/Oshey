"""Tests for rail health threshold logic (step 4)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from oshey.models.rail_health import RailHealthSample
from oshey.rail_health import assess, record_payout_outcome

_BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _seed(db_session, bank_code: str, outcomes: list[tuple[bool, int]]) -> None:
    """Seed samples with explicit, strictly-increasing timestamps (oldest
    first) rather than relying on record_payout_outcome's wall-clock
    default. assess()'s "most recent window" query orders by created_at --
    real payout webhooks (step 8) or a fast test loop can both produce
    same-resolution timestamps that would make windowing order ambiguous
    if left to the clock, so tests pin it explicitly instead.
    """
    for i, (success, latency_ms) in enumerate(outcomes):
        db_session.add(
            RailHealthSample(
                bank_code=bank_code,
                success=success,
                latency_ms=latency_ms,
                created_at=_BASE_TIME + timedelta(seconds=i),
            )
        )
    db_session.flush()


class TestRecordPayoutOutcome:
    def test_records_a_sample_with_the_given_fields(self, db_session):
        sample = record_payout_outcome(db_session, "044", True, 1234)
        assert sample.bank_code == "044"
        assert sample.success is True
        assert sample.latency_ms == 1234

        result = assess(db_session, "044")
        # Below cold-start minimum with just 1 sample -- confirms the
        # written row is actually visible to assess()'s query.
        assert result.sample_size == 1


class TestColdStart:
    def test_zero_samples_is_cold_start_and_healthy(self, db_session):
        result = assess(db_session, "044")
        assert result.cold_start is True
        assert result.status == "healthy"
        assert result.sample_size == 0
        assert result.success_rate is None

    def test_below_min_samples_is_cold_start_and_healthy(self, db_session):
        # default rail_health_cold_start_min_samples is 10 -- 9 samples,
        # even all failures, must still be treated as cold start.
        _seed(db_session, "044", [(False, 30000)] * 9)
        result = assess(db_session, "044")
        assert result.cold_start is True
        assert result.status == "healthy"
        assert result.sample_size == 9

    def test_exactly_min_samples_exits_cold_start(self, db_session):
        # default min is 10 -- 10 healthy samples should now be assessed
        # for real (and pass, since they're all healthy).
        _seed(db_session, "044", [(True, 1000)] * 10)
        result = assess(db_session, "044")
        assert result.cold_start is False
        assert result.status == "healthy"
        assert result.sample_size == 10

    def test_cold_start_is_per_bank_code(self, db_session):
        # 20 healthy samples on one bank code must not exempt a different,
        # unseen bank code from its own cold-start treatment.
        _seed(db_session, "044", [(True, 1000)] * 20)
        result = assess(db_session, "058")
        assert result.cold_start is True
        assert result.sample_size == 0


class TestHealthyDegradedBoundary:
    def test_success_rate_just_above_threshold_is_healthy(self, db_session):
        # default min_success_rate is 0.95 -- 96/100 successes clears it.
        outcomes = [(True, 1000)] * 96 + [(False, 1000)] * 4
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "healthy"
        assert result.success_rate == 0.96

    def test_success_rate_just_below_threshold_is_degraded(self, db_session):
        # 94/100 successes = 0.94, just under the 0.95 healthy floor, and
        # still comfortably above the 0.50 unavailable floor.
        outcomes = [(True, 1000)] * 94 + [(False, 1000)] * 6
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "degraded"
        assert result.success_rate == 0.94

    def test_high_success_rate_but_high_latency_is_degraded(self, db_session):
        # Success rate alone can be perfect and still fail the gate if p95
        # latency blows the threshold (default 15000ms).
        outcomes = [(True, 20000)] * 100
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "degraded"
        assert result.success_rate == 1.0
        assert result.p95_latency_ms is not None
        assert result.p95_latency_ms > 15000

    def test_latency_at_exact_threshold_is_healthy(self, db_session):
        outcomes = [(True, 15000)] * 100
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "healthy"


class TestDegradedUnavailableBoundary:
    def test_success_rate_just_above_unavailable_floor_is_degraded(self, db_session):
        # default unavailable floor is 0.50 -- 51/100 is degraded, not unavailable.
        outcomes = [(True, 1000)] * 51 + [(False, 1000)] * 49
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "degraded"
        assert result.success_rate == 0.51

    def test_success_rate_at_unavailable_floor_is_degraded(self, db_session):
        # exactly 0.50 -- assess() uses a strict less-than check, so 0.50
        # is NOT below the 0.50 floor and the boundary value itself
        # belongs to degraded, not unavailable. This test pins that
        # documented behavior rather than assuming it.
        outcomes = [(True, 1000)] * 50 + [(False, 1000)] * 50
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "degraded"
        assert result.success_rate == 0.50

    def test_success_rate_just_below_unavailable_floor_is_unavailable(self, db_session):
        outcomes = [(True, 1000)] * 49 + [(False, 1000)] * 51
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "unavailable"
        assert result.success_rate == 0.49

    def test_all_failures_is_unavailable(self, db_session):
        outcomes = [(False, 1000)] * 20
        _seed(db_session, "044", outcomes)
        result = assess(db_session, "044")
        assert result.status == "unavailable"
        assert result.success_rate == 0.0


class TestWindowing:
    def test_only_the_most_recent_window_is_considered(self, db_session):
        # default window is 100 -- seed 100 failures (would be unavailable
        # on their own), then 100 successes, oldest-to-newest. Only the
        # most recent 100 (all successes) should be assessed.
        _seed(db_session, "044", [(False, 1000)] * 100 + [(True, 1000)] * 100)
        result = assess(db_session, "044")
        assert result.status == "healthy"
        assert result.sample_size == 100
        assert result.success_rate == 1.0
