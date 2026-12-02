from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class VolunteerRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=25)
    area: str = Field(..., min_length=2, max_length=100)
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class VolunteerResponse(BaseModel):
    id: int
    name: str
    phone: str
    area: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_approved: bool
    is_available: bool
    distance_km: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True

class VolunteerApproval(BaseModel):
    is_approved: bool
    is_available: Optional[bool] = True
