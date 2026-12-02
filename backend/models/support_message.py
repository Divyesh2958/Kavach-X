from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)

from backend.database import Base


class SupportMessage(Base):
    __tablename__ = "support_messages"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Pending', 'Under Review', 'Answered')",
            name="ck_support_messages_status",
        ),
        Index("ix_support_messages_user_created_at", "user_id", "created_at"),
        Index("ix_support_messages_status_created_at", "status", "created_at"),
        Index("ix_support_messages_responded_by", "responded_by"),
    )

    id = Column(Integer, primary_key=True, index=True)
    reference_number = Column(String(40), nullable=False, unique=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="Pending", server_default="Pending")
    admin_response = Column(Text, nullable=True)
    responded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    responded_at = Column(DateTime(timezone=True), nullable=True)
