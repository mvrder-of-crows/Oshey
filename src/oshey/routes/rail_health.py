"""Rail health check + degraded-rail acknowledgement routes (step 4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from oshey.db import get_db
from oshey.models.transaction import Transaction
from oshey.models.transaction import TransactionStatus as Status
from oshey.rail_health import (
    REFUND_POLICY_PLATFORM_ABSORBS_FEE,
    REFUND_POLICY_USER_ABSORBS_FEE,
    assess,
)
from oshey.state_machine import set_refund_policy_once, transition

router = APIRouter(prefix="/transactions", tags=["rail-health"])


class RailHealthCheckResponse(BaseModel):
    status: str  # healthy | degraded | unavailable
    reason: str
    sample_size: int
    cold_start: bool
    transaction_status: str
    requires_acknowledgement: bool


class AcknowledgeDegradedRailRequest(BaseModel):
    confirm: bool


class AcknowledgeDegradedRailResponse(BaseModel):
    transaction_status: str
    refund_policy: str | None


def _get_txn_or_404(db: Session, transaction_id: str) -> Transaction:
    txn = db.get(Transaction, transaction_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return txn


@router.post("/{transaction_id}/check-rail-health", response_model=RailHealthCheckResponse)
def check_rail_health(transaction_id: str, db: Session = Depends(get_db)) -> dict:
    txn = _get_txn_or_404(db, transaction_id)

    if txn.status == Status.RECIPIENT_VERIFICATION:
        transition(db, txn, Status.RAIL_HEALTH_CHECK)
    elif txn.status != Status.RAIL_HEALTH_CHECK:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot check rail health from status {txn.status.value}",
        )

    result = assess(db, txn.recipient_bank_code)

    if result.status == "unavailable":
        transition(db, txn, Status.RAIL_UNAVAILABLE, reason=result.reason)
        db.commit()
        return {
            "status": result.status,
            "reason": result.reason,
            "sample_size": result.sample_size,
            "cold_start": result.cold_start,
            "transaction_status": txn.status.value,
            "requires_acknowledgement": False,
        }

    if result.status == "healthy":
        set_refund_policy_once(txn, REFUND_POLICY_PLATFORM_ABSORBS_FEE)
        transition(db, txn, Status.QUOTE_LOCKED, reason=result.reason)
        db.commit()
        return {
            "status": result.status,
            "reason": result.reason,
            "sample_size": result.sample_size,
            "cold_start": result.cold_start,
            "transaction_status": txn.status.value,
            "requires_acknowledgement": False,
        }

    # degraded -- stays in RAIL_HEALTH_CHECK, waits for explicit
    # acknowledge-degraded-rail before proceeding (hard gate, no silent
    # proceed, per step 4's spec).
    db.commit()
    return {
        "status": result.status,
        "reason": result.reason,
        "sample_size": result.sample_size,
        "cold_start": result.cold_start,
        "transaction_status": txn.status.value,
        "requires_acknowledgement": True,
    }


@router.post(
    "/{transaction_id}/acknowledge-degraded-rail",
    response_model=AcknowledgeDegradedRailResponse,
)
def acknowledge_degraded_rail(
    transaction_id: str,
    body: AcknowledgeDegradedRailRequest,
    db: Session = Depends(get_db),
) -> dict:
    txn = _get_txn_or_404(db, transaction_id)

    if txn.status != Status.RAIL_HEALTH_CHECK:
        raise HTTPException(
            status_code=409,
            detail=f"No pending degraded-rail decision from status {txn.status.value}",
        )

    # Re-assess rather than trusting a client-cached "degraded" verdict --
    # the rail's real-time status may have moved between the check call
    # and this one.
    result = assess(db, txn.recipient_bank_code)

    if result.status == "unavailable":
        transition(db, txn, Status.RAIL_UNAVAILABLE, reason=result.reason)
        db.commit()
        return {"transaction_status": txn.status.value, "refund_policy": txn.refund_policy}

    if result.status == "healthy":
        # Rail recovered between the check and the acknowledgement call --
        # proceed on the healthy path regardless of the user's confirm
        # value, since there's no longer a degraded warning to confirm.
        set_refund_policy_once(txn, REFUND_POLICY_PLATFORM_ABSORBS_FEE)
        transition(
            db, txn, Status.QUOTE_LOCKED, reason=f"recovered before acknowledgement: {result.reason}"
        )
        db.commit()
        return {"transaction_status": txn.status.value, "refund_policy": txn.refund_policy}

    if not body.confirm:
        transition(db, txn, Status.CANCELLED, reason="user declined degraded-rail warning")
        db.commit()
        return {"transaction_status": txn.status.value, "refund_policy": txn.refund_policy}

    set_refund_policy_once(txn, REFUND_POLICY_USER_ABSORBS_FEE)
    transition(db, txn, Status.QUOTE_LOCKED, reason=f"user acknowledged degraded rail: {result.reason}")
    db.commit()
    return {"transaction_status": txn.status.value, "refund_policy": txn.refund_policy}
