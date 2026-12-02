from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_admin, get_current_user, rate_limiter
from backend.models import SupportMessage, User
from backend.schemas.support import (
    AdminSupportMessageItem,
    AdminSupportMessagesPage,
    SupportMessageCreate,
    SupportMessageCreated,
    SupportMessageItem,
    SupportMessagesPage,
    SupportResponseCreate,
    SupportResponseSaved,
    SupportReviewUpdate,
)

router = APIRouter(tags=["User Support"])


def _support_message_item(message: SupportMessage) -> dict:
    return {
        "reference_number": message.reference_number,
        "message": message.message,
        "status": message.status,
        "admin_response": message.admin_response,
        "created_at": message.created_at,
        "responded_at": message.responded_at,
    }


def _admin_support_message_item(message: SupportMessage, user: User) -> dict:
    return {
        **_support_message_item(message),
        "id": message.id,
        "user_id": user.id,
        "user_name": user.full_name,
        "user_email": user.email,
        "updated_at": message.updated_at,
        "responded_by": message.responded_by,
    }


@router.post(
    "/support/messages",
    response_model=SupportMessageCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limiter(max_requests=5, window_seconds=300))],
)
def create_support_message(
    message_in: SupportMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    message_text = message_in.message.strip()
    if len(message_text) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide at least 10 non-whitespace characters.",
        )

    message = SupportMessage(
        reference_number=f"KX-SUP-{uuid4().hex.upper()}",
        user_id=current_user.id,
        message=message_text,
        status="Pending",
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.get("/support/messages", response_model=SupportMessagesPage)
def list_my_support_messages(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(SupportMessage).filter(SupportMessage.user_id == current_user.id)
    total = query.count()
    messages = (
        query.order_by(SupportMessage.created_at.desc(), SupportMessage.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "messages": [_support_message_item(message) for message in messages],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/support/messages/{message_id}", response_model=SupportMessageItem)
def get_my_support_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    message = (
        db.query(SupportMessage)
        .filter(
            SupportMessage.id == message_id,
            SupportMessage.user_id == current_user.id,
        )
        .first()
    )
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support message not found.")
    return _support_message_item(message)


@router.get(
    "/admin/support/messages",
    response_model=AdminSupportMessagesPage,
    dependencies=[Depends(get_current_admin)],
)
def list_support_messages_for_admin(
    status_filter: Optional[str] = Query(
        None,
        alias="status",
        pattern="^(Pending|Under Review|Answered)$",
    ),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(SupportMessage, User).join(User, SupportMessage.user_id == User.id)
    if status_filter:
        query = query.filter(SupportMessage.status == status_filter)
    total = query.count()
    rows = (
        query.order_by(SupportMessage.created_at.desc(), SupportMessage.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "messages": [_admin_support_message_item(message, user) for message, user in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get(
    "/admin/support/messages/{message_id}",
    response_model=AdminSupportMessageItem,
    dependencies=[Depends(get_current_admin)],
)
def get_support_message_for_admin(
    message_id: int,
    db: Session = Depends(get_db),
):
    row = (
        db.query(SupportMessage, User)
        .join(User, SupportMessage.user_id == User.id)
        .filter(SupportMessage.id == message_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support message not found.")
    return _admin_support_message_item(*row)


@router.patch(
    "/admin/support/messages/{message_id}/status",
    response_model=AdminSupportMessageItem,
    dependencies=[Depends(get_current_admin)],
)
def mark_support_message_under_review(
    message_id: int,
    update_in: SupportReviewUpdate,
    db: Session = Depends(get_db),
):
    row = (
        db.query(SupportMessage, User)
        .join(User, SupportMessage.user_id == User.id)
        .filter(SupportMessage.id == message_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support message not found.")
    message, user = row
    if message.status == "Answered":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An answered support message cannot be moved back to review.",
        )
    message.status = update_in.status
    message.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(message)
    return _admin_support_message_item(message, user)


@router.post(
    "/admin/support/messages/{message_id}/respond",
    response_model=SupportResponseSaved,
)
def respond_to_support_message(
    message_id: int,
    response_in: SupportResponseCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    response_text = response_in.admin_response.strip()
    if not response_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The support response cannot be empty.",
        )

    message = db.query(SupportMessage).filter(SupportMessage.id == message_id).first()
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support message not found.")
    if message.status == "Answered":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This support message has already been answered.",
        )

    now = datetime.now(timezone.utc)
    message.admin_response = response_text
    message.responded_by = admin.id
    message.status = "Answered"
    message.responded_at = now
    message.updated_at = now
    db.commit()
    db.refresh(message)
    return {
        "reference_number": message.reference_number,
        "status": message.status,
        "admin_response": message.admin_response,
        "responded_at": message.responded_at,
    }
