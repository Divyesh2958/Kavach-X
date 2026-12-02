import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User, SOSRecord
from backend.schemas.sos import (
    SOSTriggerRequest,
    SOSTriggerResponse,
    SOSRecordResponse,
    SOSStatusUpdate
)
from backend.services.notification_service import NotificationService
from backend.dependencies import get_optional_current_user, get_current_user, rate_limiter
from backend.config import settings

router = APIRouter(prefix="/sos", tags=["SOS Emergency"])

@router.post("/trigger", response_model=SOSTriggerResponse, dependencies=[Depends(rate_limiter(15, 60))])
def trigger_sos(
    sos_in: SOSTriggerRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """
    Emergency SOS Activation:
    - For Authenticated Users: Sends SMS alert to all verified emergency contacts and saves record in database.
    - For Guest Users: Sends SMS alert strictly to the specified personal emergency phone; does not create a user account or permanent user history.
    """
    is_guest = current_user is None

    # Validate guest phone requirement
    if is_guest and not sos_in.guest_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Guest emergency mode requires a valid emergency contact phone number."
        )

    # Dispatch alerts via notification service
    dispatch_result = NotificationService.dispatch_sos(
        db=db,
        user=current_user,
        guest_phone=sos_in.guest_phone,
        latitude=sos_in.latitude,
        longitude=sos_in.longitude,
        address=sos_in.location_address
    )

    sos_record_id = None

    # For authenticated users, persist record in PostgreSQL
    if not is_guest:
        sos_record = SOSRecord(
            user_id=current_user.id,
            latitude=sos_in.latitude,
            longitude=sos_in.longitude,
            location_address=sos_in.location_address or "Current GPS Location",
            status="ACTIVE",
            session_id=settings.APP_SESSION_ID if settings.DEMO_MODE else None,
            sms_status=json.dumps(dispatch_result),
            emergency_type=sos_in.emergency_type or "GENERAL_SOS",
            notes=sos_in.notes
        )
        db.add(sos_record)
        db.commit()
        db.refresh(sos_record)
        sos_record_id = sos_record.id

    maps_link = None
    if sos_in.latitude is not None and sos_in.longitude is not None:
        maps_link = f"https://www.google.com/maps?q={sos_in.latitude},{sos_in.longitude}"

    return {
        "status": dispatch_result.get("status", "DISPATCHED"),
        "sos_id": sos_record_id,
        "is_guest": is_guest,
        "dispatched_to": dispatch_result.get("recipients", []),
        "sms_status": dispatch_result.get("status", "DELIVERED"),
        "sms_provider": dispatch_result.get("provider", "Twilio"),
        "google_maps_link": maps_link,
        "message": dispatch_result.get("message", "Emergency alert dispatched."),
        "timestamp": datetime.now(timezone.utc)
    }

@router.get("/history", response_model=List[SOSRecordResponse])
def get_sos_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Return historical SOS events for the authenticated user only."""
    records = (
        db.query(SOSRecord)
        .filter(SOSRecord.user_id == current_user.id)
        .order_by(SOSRecord.created_at.desc())
        .all()
    )
    result = []
    for r in records:
        result.append(SOSRecordResponse(
            id=r.id,
            user_id=r.user_id,
            user_name=current_user.full_name,
            user_phone=current_user.phone,
            latitude=r.latitude,
            longitude=r.longitude,
            location_address=r.location_address,
            status=r.status,
            emergency_type=r.emergency_type,
            sms_status=r.sms_status,
            session_id=r.session_id,
            created_at=r.created_at
        ))
    return result

@router.get("/{sos_id}", response_model=SOSRecordResponse)
def get_sos_detail(
    sos_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve details of a specific SOS emergency event (authenticated user's own record or admin)."""
    query = db.query(SOSRecord).filter(SOSRecord.id == sos_id)
    if current_user.role != "admin":
        query = query.filter(SOSRecord.user_id == current_user.id)

    record = query.first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS emergency record not found.")

    return SOSRecordResponse(
        id=record.id,
        user_id=record.user_id,
        user_name=record.user.full_name if record.user else "Guest User",
        user_phone=record.user.phone if record.user else "N/A",
        latitude=record.latitude,
        longitude=record.longitude,
        location_address=record.location_address,
        status=record.status,
        emergency_type=record.emergency_type,
        sms_status=record.sms_status,
        session_id=record.session_id,
        created_at=record.created_at
    )

@router.patch("/{sos_id}/status", response_model=SOSRecordResponse)
def update_sos_status(
    sos_id: int,
    status_in: SOSStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mark an active SOS event as RESOLVED or CANCELLED."""
    query = db.query(SOSRecord).filter(SOSRecord.id == sos_id)
    if current_user.role != "admin":
        query = query.filter(SOSRecord.user_id == current_user.id)

    record = query.first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS emergency record not found.")

    record.status = status_in.status
    if status_in.notes:
        record.notes = (record.notes or "") + f"\n[{datetime.now(timezone.utc).isoformat()}] {status_in.notes}"

    db.commit()
    db.refresh(record)

    return SOSRecordResponse(
        id=record.id,
        user_id=record.user_id,
        user_name=record.user.full_name if record.user else "Guest User",
        user_phone=record.user.phone if record.user else "N/A",
        latitude=record.latitude,
        longitude=record.longitude,
        location_address=record.location_address,
        status=record.status,
        emergency_type=record.emergency_type,
        sms_status=record.sms_status,
        session_id=record.session_id,
        created_at=record.created_at
    )
