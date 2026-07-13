"""Tests for the transaction creation/read routes (gap-fill built at step 4
-- see routes/transactions.py's module docstring)."""

from __future__ import annotations


class TestCreateTransaction:
    def test_creates_and_returns_initiated_transaction(self, client):
        response = client.post(
            "/transactions",
            json={
                "sender_ref": "sender-1",
                "recipient_ref": "recipient-1",
                "recipient_bank_code": "044",
                "amount": "100.5",
                "source_currency": "PI",
                "target_currency": "NGN",
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "INITIATED"
        assert body["refund_policy"] is None
        assert body["recipient_bank_code"] == "044"


class TestGetTransaction:
    def test_404_for_unknown_transaction(self, client):
        response = client.get("/transactions/does-not-exist")
        assert response.status_code == 404

    def test_returns_transaction_with_empty_transition_history_when_new(self, client):
        created = client.post(
            "/transactions",
            json={
                "sender_ref": "s",
                "recipient_ref": "r",
                "recipient_bank_code": "044",
                "amount": "10",
                "source_currency": "PI",
                "target_currency": "NGN",
            },
        ).json()

        response = client.get(f"/transactions/{created['id']}")
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == created["id"]
        assert body["transition_history"] == []

    def test_transition_history_populates_after_state_changes(self, client, db_session):
        from oshey.models.transaction import Transaction
        from oshey.models.transaction import TransactionStatus as Status
        from oshey.state_machine import transition

        txn = Transaction(
            sender_ref="s",
            recipient_ref="r",
            recipient_bank_code="044",
            amount="10",
            source_currency="PI",
            target_currency="NGN",
        )
        db_session.add(txn)
        db_session.flush()
        transition(db_session, txn, Status.RECIPIENT_VERIFICATION)
        transition(db_session, txn, Status.CANCELLED)
        db_session.commit()

        response = client.get(f"/transactions/{txn.id}")
        body = response.json()
        assert len(body["transition_history"]) == 2
        assert body["transition_history"][-1]["to_status"] == "CANCELLED"
