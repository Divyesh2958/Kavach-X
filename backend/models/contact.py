from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship as orm_relationship
from backend.database import Base

class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(25), nullable=False)
    relationship = Column(String(50), nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint('user_id', 'phone', name='uq_user_contact_phone'),
    )

    # Relationships
    user = orm_relationship("User", back_populates="emergency_contacts")
    verifications = orm_relationship("ContactVerification", back_populates="contact", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<EmergencyContact id={self.id} name='{self.name}' phone='{self.phone}' verified={self.is_verified}>"


class ContactVerification(Base):
    __tablename__ = "contact_verifications"

    id = Column(Integer, primary_key=True, index=True)
    contact_id = Column(Integer, ForeignKey("emergency_contacts.id", ondelete="CASCADE"), nullable=False, index=True)
    otp_hash = Column(String(255), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    verified_at = Column(DateTime, nullable=True)
    attempts = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    contact = orm_relationship("EmergencyContact", back_populates="verifications")

    def __repr__(self):
        return f"<ContactVerification id={self.id} contact_id={self.contact_id} attempts={self.attempts}>"

