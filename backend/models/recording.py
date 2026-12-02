from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base

class Recording(Base):
    __tablename__ = "recordings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    sos_id = Column(Integer, ForeignKey("sos_records.id", ondelete="SET NULL"), nullable=True, index=True)
    file_path = Column(String(255), nullable=False)
    file_name = Column(String(150), nullable=True)
    mime_type = Column(String(50), default="audio/webm", nullable=False)
    duration = Column(Float, default=0.0, nullable=False)
    file_size = Column(Integer, default=0, nullable=False)
    session_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user = relationship("User", back_populates="recordings")
    sos_record = relationship("SOSRecord", back_populates="recordings")

    def __repr__(self):
        return f"<Recording id={self.id} user_id={self.user_id} duration={self.duration}s>"
