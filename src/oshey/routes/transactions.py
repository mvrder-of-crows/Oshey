"""Transaction creation + read routes.

Step 2's "New commands or APIs" section named `POST /transactions` and
`GET /transactions/{id}` as the eventual API surface, but step 2's own
"Files to touch" list didn't include route files -- step 2 only built the
model/state-machine layer. Steps 3 and 4 both assume a transaction already
exists at a real id before their own routes (`/transactions/{id}/verify-
recipient`, `/transactions/{id}/check-rail-health`) can be exercised.

Built here, at step 4, as the minimal gap-fill those routes need. Kept
intentionally thin -- creation just persists an INITIATED transaction, no
verification/rail logic lives here (that's step 3's and step 4's own
route modules).
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from oshey.db import get_db
from oshey.models.transaction import Transaction
from oshey.models.transition_log import TransitionLog

router = APIRouter(prefix="/transactions", tags=["transactions"])


class CreateTransactionRequest(BaseModel):
    sender_ref: str
    recipient_ref: str
    recipient_bank_code: str
    amount: Decimal
    source_currency: str
    target_currency: str


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sender_ref: str
    recipient_ref: str
    recipient_bank_code: str
    amount: Decimal
    source_currency: str
    target_currency: str
    status: str
    refund_policy: str | None
    created_at: str
    updated_at: str


class TransitionLogEntry(BaseModel):
    from_status: str
    to_status: str
    reason: str | None
    created_at: str


class TransactionDetailResponse(TransactionResponse):
    transition_history: list[TransitionLogEntry]


def _serialize(txn: Transaction) -> dict:
    return {
        "id": txn.id,
        "sender_ref": txn.sender_ref,
        "recipient_ref": txn.recipient_ref,
        "recipient_bank_code": txn.recipient_bank_code,
        "amount": txn.amount,
        "source_currency": txn.source_currency,
        "target_currency": txn.target_currency,
        "status": txn.status.value,
        "refund_policy": txn.refund_policy,
        "created_at": txn.created_at.isoformat(),
        "updated_at": txn.updated_at.isoformat(),
    }


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def create_transaction(body: CreateTransactionRequest, db: Session = Depends(get_db)) -> dict:
    txn = Transaction(
        sender_ref=body.sender_ref,
        recipient_ref=body.recipient_ref,
        recipient_bank_code=body.recipient_bank_code,
        amount=body.amount,
        source_currency=body.source_currency,
        target_currency=body.target_currency,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return _serialize(txn)


@router.get("/{transaction_id}", response_model=TransactionDetailResponse)
def get_transaction(transaction_id: str, db: Session = Depends(get_db)) -> dict:
    txn = db.get(Transaction, transaction_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")

    logs = (
        db.query(TransitionLog)
        .filter(TransitionLog.transaction_id == txn.id)
        .order_by(TransitionLog.created_at)
        .all()
    )
    body = _serialize(txn)
    body["transition_history"] = [
        {
            "from_status": log.from_status,
            "to_status": log.to_status,
            "reason": log.reason,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
    return body
