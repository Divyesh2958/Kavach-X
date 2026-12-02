from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class RecordingResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    sos_id: Optional[int] = None
    file_name: Optional[str] = None
    duration: float
    file_size: int
    mime_type: str
    audio_url: str
    created_at: datetime

    class Config:
        from_attributes = True

class RecordingUploadResponse(BaseModel):
    message: str
    recording: Optional[RecordingResponse] = None
    is_guest: bool
