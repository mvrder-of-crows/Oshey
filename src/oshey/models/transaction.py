"""Transaction model -- the core money-movement record.

State changes must go through state_machine.transition(), never a direct
`.status = ...` assignment, so every change produces exactly one
transition_log row (step 2 done criteria).
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, Enum, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from oshey.db import Base


class TransactionStatus(str, enum.Enum):
    """Spec section 6 states, plus terminal failure/refund branches."""

    INITIATED = "INITIATED"
    RECIPIENT_VERIFICATION = "RECIPIENT_VERIFICATION"
    RAIL_HEALTH_CHECK = "RAIL_HEALTH_CHECK"
    QUOTE_LOCKED = "QUOTE_LOCKED"
    USER_CONFIRMED = "USER_CONFIRMED"
    SWAP_EXECUTING = "SWAP_EXECUTING"
    ESCROW_HELD = "ESCROW_HELD"
    FIAT_PAYOUT_INITIATED = "FIAT_PAYOUT_INITIATED"
    PAYOUT_PENDING = "PAYOUT_PENDING"
    PAYOUT_CONFIRMED = "PAYOUT_CONFIRMED"
    ESCROW_RELEASED = "ESCROW_RELEASED"
    COMPLETED = "COMPLETED"

    # Terminal failure / refund branches.
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    CANCELLED = "CANCELLED"  # user-initiated -- never set by a system/rail check
    RAIL_UNAVAILABLE = "RAIL_UNAVAILABLE"  # system-detected rail health failure
    SWAP_FAILED = "SWAP_FAILED"
    PAYOUT_FAILED = "PAYOUT_FAILED"
    REFUND_INITIATED = "REFUND_INITIATED"
    REFUNDED = "REFUNDED"


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)

    sender_ref: Mapped[str] = mapped_column(String(255))
    recipient_ref: Mapped[str] = mapped_column(String(255))
    # Bank code the rail-health gate (step 4) assesses -- the payout
    # partner's Name Enquiry (step 3) is what resolves/validates this.
    recipient_bank_code: Mapped[str] = mapped_column(String(32))

    amount: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=8))
    source_currency: Mapped[str] = mapped_column(String(16))
    target_currency: Mapped[str] = mapped_column(String(16))

    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus, native_enum=False, length=32),
        default=TransactionStatus.INITIATED,
        nullable=False,
    )

    # Locked once, at the RAIL_HEALTH_CHECK transition, and never mutated
    # after (spec section 6: "locked at initiation and never changes
    # mid-transaction"). None before that transition happens.
    refund_policy: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )
