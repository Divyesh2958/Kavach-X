from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class ContactCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=25)
    relationship: str = Field(..., min_length=2, max_length=50)

class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, min_length=7, max_length=25)
    relationship: Optional[str] = Field(None, min_length=2, max_length=50)

class ContactResponse(BaseModel):
    id: int
    user_id: int
    name: str
    phone: str
    relationship: str
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True

class ContactSendOTPResponse(BaseModel):
    message: str
    contact_id: int
    expires_in_minutes: int
    mock_otp: Optional[str] = None # Returned only in local DEMO_MODE for effortless college project evaluation

class ContactVerifyOTP(BaseModel):
    otp: str = Field(..., min_length=4, max_length=10)

class ContactVerifyResponse(BaseModel):
    message: str
    contact_id: int
    is_verified: bool
