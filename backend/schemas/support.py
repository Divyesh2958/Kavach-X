from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SupportMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=10, max_length=5000)


class SupportResponseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_response: str = Field(min_length=1, max_length=5000)


class SupportReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["Under Review"]


class SupportMessageCreated(BaseModel):
    reference_number: str
    status: str
    created_at: datetime


class SupportMessageItem(BaseModel):
    reference_number: str
    message: str
    status: str
    admin_response: Optional[str] = None
    created_at: datetime
    responded_at: Optional[datetime] = None


class SupportMessagesPage(BaseModel):
    messages: List[SupportMessageItem]
    total: int
    limit: int
    offset: int


class AdminSupportMessageItem(SupportMessageItem):
    id: int
    user_id: int
    user_name: str
    user_email: str
    updated_at: datetime
    responded_by: Optional[int] = None


class AdminSupportMessagesPage(BaseModel):
    messages: List[AdminSupportMessageItem]
    total: int
    limit: int
    offset: int


class SupportResponseSaved(BaseModel):
    reference_number: str
    status: str
    admin_response: str
    responded_at: datetime
