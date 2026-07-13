"""Tests for the rail-health gate routes (step 4): /check-rail-health and
/acknowledge-degraded-rail. Uses the `client` fixture (conftest.py) --
same in-memory db_session as direct-db assertions in the same test.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from oshey.models.rail_health import RailHealthSample
from oshey.models.transaction import Transaction
from oshey.models.transaction import TransactionStatus as Status
from oshey.state_machine import transition

_BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _create_txn_at_rail_health_check(db_session, bank_code: str = "044") -> Transaction:
    """A transaction already advanced to RAIL_HEALTH_CHECK -- the state
    check-rail-health expects to be called from (it also accepts
    RECIPIENT_VERIFICATION and advances it itself, tested separately).
    """
    txn = Transaction(
        sender_ref="sender-1",
        recipient_ref="recipient-1",
        recipient_bank_code=bank_code,
        amount="100.00000000",
        source_currency="PI",
        target_currency="NGN",
    )
    db_session.add(txn)
    db_session.flush()
    transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
    transition(db_session, txn, Status.RAIL_HEALTH_CHECK)
    db_session.commit()
    return txn


def _seed_samples(
    db_session, bank_code: str, outcomes: list[tuple[bool, int]], start_offset: int = 0
) -> None:
    """start_offset (seconds) lets a second seeding call in the same test
    guarantee its samples are chronologically later than a first call's --
    see test_rail_health.py's _seed() docstring for why relying on wall-
    clock resolution across repeated calls isn't safe here.
    """
    for i, (success, latency_ms) in enumerate(outcomes):
        db_session.add(
            RailHealthSample(
                bank_code=bank_code,
                success=success,
                latency_ms=latency_ms,
                created_at=_BASE_TIME + timedelta(seconds=start_offset + i),
            )
        )
    db_session.commit()


class TestCheckRailHealthRoute:
    def test_404_for_unknown_transaction(self, client):
        response = client.post("/transactions/does-not-exist/check-rail-health")
        assert response.status_code == 404

    def test_advances_recipient_verification_to_rail_health_check_first(self, client, db_session):
        txn = Transaction(
            sender_ref="s",
            recipient_ref="r",
            recipient_bank_code="044",
            amount="10.0",
            source_currency="PI",
            target_currency="NGN",
        )
        db_session.add(txn)
        db_session.flush()
        transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
        db_session.commit()

        response = client.post(f"/transactions/{txn.id}/check-rail-health")
        assert response.status_code == 200
        # Cold start (no samples yet for "044") -> healthy -> QUOTE_LOCKED.
        assert response.json()["transaction_status"] == Status.QUOTE_LOCKED.value

    def test_409_from_an_unrelated_state(self, client, db_session):
        txn = Transaction(
            sender_ref="s",
            recipient_ref="r",
            recipient_bank_code="044",
            amount="10.0",
            source_currency="PI",
            target_currency="NGN",
        )
        db_session.add(txn)
        db_session.commit()  # still INITIATED

        response = client.post(f"/transactions/{txn.id}/check-rail-health")
        assert response.status_code == 409

    def test_healthy_result_locks_platform_absorbs_fee_and_advances(self, client, db_session):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(True, 1000)] * 50)

        response = client.post(f"/transactions/{txn.id}/check-rail-health")
        body = response.json()

        assert response.status_code == 200
        assert body["status"] == "healthy"
        assert body["requires_acknowledgement"] is False
        assert body["transaction_status"] == Status.QUOTE_LOCKED.value

        db_session.refresh(txn)
        assert txn.refund_policy == "platform_absorbs_fee"

    def test_unavailable_result_routes_to_rail_unavailable_not_cancelled(self, client, db_session):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(False, 1000)] * 50)

        response = client.post(f"/transactions/{txn.id}/check-rail-health")
        body = response.json()

        assert response.status_code == 200
        assert body["status"] == "unavailable"
        assert body["transaction_status"] == Status.RAIL_UNAVAILABLE.value
        assert body["transaction_status"] != Status.CANCELLED.value

        db_session.refresh(txn)
        # A system-detected rail failure must never write a refund policy
        # implying the user made a choice -- nothing was ever confirmed.
        assert txn.refund_policy is None

    def test_degraded_result_stays_in_rail_health_check_pending_acknowledgement(
        self, client, db_session
    ):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        # 94/100 -- degraded per test_rail_health.py's boundary tests.
        _seed_samples(db_session, "044", [(True, 1000)] * 94 + [(False, 1000)] * 6)

        response = client.post(f"/transactions/{txn.id}/check-rail-health")
        body = response.json()

        assert response.status_code == 200
        assert body["status"] == "degraded"
        assert body["requires_acknowledgement"] is True
        assert body["transaction_status"] == Status.RAIL_HEALTH_CHECK.value

        db_session.refresh(txn)
        assert txn.refund_policy is None  # not set until acknowledged


class TestAcknowledgeDegradedRailRoute:
    def test_404_for_unknown_transaction(self, client):
        response = client.post(
            "/transactions/does-not-exist/acknowledge-degraded-rail", json={"confirm": True}
        )
        assert response.status_code == 404

    def test_409_if_not_currently_in_rail_health_check(self, client, db_session):
        txn = Transaction(
            sender_ref="s",
            recipient_ref="r",
            recipient_bank_code="044",
            amount="10.0",
            source_currency="PI",
            target_currency="NGN",
        )
        db_session.add(txn)
        db_session.commit()  # still INITIATED, no pending decision

        response = client.post(
            f"/transactions/{txn.id}/acknowledge-degraded-rail", json={"confirm": True}
        )
        assert response.status_code == 409

    def test_confirm_true_advances_with_user_absorbs_fee(self, client, db_session):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(True, 1000)] * 94 + [(False, 1000)] * 6)
        client.post(f"/transactions/{txn.id}/check-rail-health")  # sets up degraded/pending

        response = client.post(
            f"/transactions/{txn.id}/acknowledge-degraded-rail", json={"confirm": True}
        )
        body = response.json()

        assert response.status_code == 200
        assert body["transaction_status"] == Status.QUOTE_LOCKED.value
        assert body["refund_policy"] == "user_absorbs_fee"

    def test_confirm_false_cancels_as_user_initiated_not_rail_unavailable(self, client, db_session):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(True, 1000)] * 94 + [(False, 1000)] * 6)
        client.post(f"/transactions/{txn.id}/check-rail-health")

        response = client.post(
            f"/transactions/{txn.id}/acknowledge-degraded-rail", json={"confirm": False}
        )
        body = response.json()

        assert response.status_code == 200
        assert body["transaction_status"] == Status.CANCELLED.value
        assert body["transaction_status"] != Status.RAIL_UNAVAILABLE.value

        detail = client.get(f"/transactions/{txn.id}").json()
        assert detail["transition_history"][-1]["reason"] == "user declined degraded-rail warning"

    def test_rail_recovering_before_acknowledgement_proceeds_healthy_regardless_of_confirm(
        self, client, db_session
    ):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(True, 1000)] * 94 + [(False, 1000)] * 6)
        client.post(f"/transactions/{txn.id}/check-rail-health")  # degraded, pending

        # Rail recovers before the user acts -- new healthy samples land,
        # chronologically after the first wave.
        _seed_samples(db_session, "044", [(True, 1000)] * 100, start_offset=1000)

        response = client.post(
            f"/transactions/{txn.id}/acknowledge-degraded-rail", json={"confirm": False}
        )
        body = response.json()

        assert response.status_code == 200
        assert body["transaction_status"] == Status.QUOTE_LOCKED.value
        assert body["refund_policy"] == "platform_absorbs_fee"

    def test_rail_going_unavailable_before_acknowledgement_overrides_confirm(
        self, client, db_session
    ):
        txn = _create_txn_at_rail_health_check(db_session, bank_code="044")
        _seed_samples(db_session, "044", [(True, 1000)] * 94 + [(False, 1000)] * 6)
        client.post(f"/transactions/{txn.id}/check-rail-health")  # degraded, pending

        # Rail deteriorates further before the user acts, chronologically
        # after the first wave.
        _seed_samples(db_session, "044", [(False, 1000)] * 100, start_offset=1000)

        response = client.post(
            f"/transactions/{txn.id}/acknowledge-degraded-rail", json={"confirm": True}
        )
        body = response.json()

        assert response.status_code == 200
        assert body["transaction_status"] == Status.RAIL_UNAVAILABLE.value
        assert body["refund_policy"] is None
