from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class AdminDashboardStats(BaseModel):
    total_users: int
    total_sos_attempts: int
    active_sos: int
    total_recordings: int
    total_volunteers: int
    pending_volunteers: int
    demo_mode: bool
    app_session_id: str


class AdminActivityItem(BaseModel):
    type: str
    title: str
    description: str
    status: Optional[str] = None
    created_at: datetime


class AdminUserListItem(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str
    role: str
    contacts_count: int
    verified_contacts_count: int
    sos_count: int
    created_at: datetime

    class Config:
        from_attributes = True
