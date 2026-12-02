from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base

class SOSRecord(Base):
    __tablename__ = "sos_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_address = Column(Text, nullable=True)
    status = Column(String(30), default="ACTIVE", nullable=False) # 'ACTIVE', 'RESOLVED', 'CANCELLED'
    session_id = Column(String(100), nullable=True, index=True) # local demo isolation
    sms_status = Column(Text, nullable=True) # JSON or descriptive status of notifications sent
    emergency_type = Column(String(50), default="GENERAL_SOS", nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="sos_records")
    recordings = relationship("Recording", back_populates="sos_record")

    def __repr__(self):
        return f"<SOSRecord id={self.id} user_id={self.user_id} status='{self.status}'>"
