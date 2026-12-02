from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class SOSTriggerRequest(BaseModel):
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_address: Optional[str] = None
    guest_phone: Optional[str] = Field(None, min_length=7, max_length=25)
    emergency_type: Optional[str] = "GENERAL_SOS"
    notes: Optional[str] = None

class SOSTriggerResponse(BaseModel):
    status: str
    sos_id: Optional[int] = None
    is_guest: bool
    dispatched_to: List[str]
    sms_status: str
    sms_provider: str
    google_maps_link: Optional[str] = None
    message: str
    timestamp: datetime

class SOSRecordResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    user_phone: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_address: Optional[str] = None
    status: str
    emergency_type: Optional[str] = None
    sms_status: Optional[str] = None
    session_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class SOSStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(ACTIVE|RESOLVED|CANCELLED)$")
    notes: Optional[str] = None
