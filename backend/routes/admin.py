import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User, EmergencyContact, SOSRecord, Recording, Volunteer
from backend.schemas.auth import UserLogin, Token
from backend.schemas.admin import AdminActivityItem, AdminDashboardStats, AdminUserListItem
from backend.schemas.sos import SOSRecordResponse
from backend.schemas.recording import RecordingResponse
from backend.schemas.volunteer import VolunteerResponse, VolunteerApproval
from backend.services.auth_service import verify_password, create_access_token, hash_password
from backend.dependencies import get_current_admin, rate_limiter
from backend.config import settings

router = APIRouter(prefix="/admin", tags=["Admin Portal"])

@router.post("/login", response_model=Token, dependencies=[Depends(rate_limiter(15, 60))])
def admin_login(login_in: UserLogin, db: Session = Depends(get_db)):
    """Authenticate administrator credentials and return admin JWT."""
    user = db.query(User).filter(User.email == login_in.email.lower().strip()).first()
    if not user or not verify_password(login_in.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Account does not have administrator privileges."
        )

    token = create_access_token(data={
        "sub": str(user.id),
        "user_id": user.id,
        "email": user.email,
        "role": user.role
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role
    }

@router.get("/dashboard", response_model=AdminDashboardStats)
def get_dashboard_stats(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Retrieve high-level emergency analytics and operational statistics."""
    total_users = db.query(User).filter(User.role == "user").count()
    
    # SOS attempts query - respect demo session in demo mode
    sos_query = db.query(SOSRecord)
    if settings.DEMO_MODE:
        sos_query = sos_query.filter(
            (SOSRecord.session_id == settings.APP_SESSION_ID) | 
            (SOSRecord.session_id == "seed_demo")
        )
    
    total_sos = sos_query.count()
    active_sos = sos_query.filter(SOSRecord.status == "ACTIVE").count()
    total_recs = db.query(Recording).count()
    total_vols = db.query(Volunteer).count()
    pending_vols = db.query(Volunteer).filter(Volunteer.is_approved == False).count()

    return {
        "total_users": total_users,
        "total_sos_attempts": total_sos,
        "active_sos": active_sos,
        "total_recordings": total_recs,
        "total_volunteers": total_vols,
        "pending_volunteers": pending_vols,
        "demo_mode": settings.DEMO_MODE,
        "app_session_id": settings.APP_SESSION_ID
    }


@router.get("/activity", response_model=List[AdminActivityItem])
def get_recent_activity(
    limit: int = Query(100, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Return recent saved SOS, account, volunteer, and recording events."""
    events = []

    sos_query = db.query(SOSRecord)
    if settings.DEMO_MODE:
        sos_query = sos_query.filter(
            (SOSRecord.session_id == settings.APP_SESSION_ID) |
            (SOSRecord.session_id == "seed_demo")
        )
    for record in sos_query.order_by(SOSRecord.created_at.desc()).limit(limit).all():
        name = record.user.full_name if record.user else "Guest user"
        events.append({
            "type": "sos",
            "title": "Emergency alert triggered",
            "description": f"{name} · {record.emergency_type or 'General SOS'}",
            "status": record.status,
            "created_at": record.created_at
        })

    for user in (
        db.query(User)
        .filter(User.role == "user")
        .order_by(User.created_at.desc())
        .limit(limit)
        .all()
    ):
        events.append({
            "type": "user_registration",
            "title": "Account registered",
            "description": f"{user.full_name} · {user.email}",
            "status": None,
            "created_at": user.created_at
        })

    for volunteer in (
        db.query(Volunteer)
        .order_by(Volunteer.created_at.desc())
        .limit(limit)
        .all()
    ):
        events.append({
            "type": "volunteer_application",
            "title": "Volunteer application submitted",
            "description": f"{volunteer.name} · {volunteer.area}",
            "status": "Approved" if volunteer.is_approved else "Pending",
            "created_at": volunteer.created_at
        })

    for recording in (
        db.query(Recording)
        .order_by(Recording.created_at.desc())
        .limit(limit)
        .all()
    ):
        events.append({
            "type": "recording",
            "title": "Audio evidence uploaded",
            "description": recording.file_name or f"Recording #{recording.id}",
            "status": None,
            "created_at": recording.created_at
        })

    def timestamp(event):
        created_at = event["created_at"]
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return created_at.timestamp()

    return sorted(events, key=timestamp, reverse=True)[:limit]


@router.get("/users", response_model=List[AdminUserListItem])
def list_users(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all registered users with emergency contact summary and activity."""
    users = db.query(User).filter(User.role == "user").order_by(User.created_at.desc()).all()
    results = []
    for u in users:
        c_count = len(u.emergency_contacts)
        vc_count = sum(1 for c in u.emergency_contacts if c.is_verified)
        sos_c = len(u.sos_records)
        results.append(AdminUserListItem(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            phone=u.phone,
            role=u.role,
            contacts_count=c_count,
            verified_contacts_count=vc_count,
            sos_count=sos_c,
            created_at=u.created_at
        ))
    return results

@router.get("/sos-records", response_model=List[SOSRecordResponse])
def get_sos_records(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    List SOS emergency incidents:
    - In LOCAL DEMO MODE: isolates current application session and seeded demo records.
    - In PRODUCTION MODE: lists all historical records.
    """
    query = db.query(SOSRecord)
    if settings.DEMO_MODE:
        query = query.filter(
            (SOSRecord.session_id == settings.APP_SESSION_ID) | 
            (SOSRecord.session_id == "seed_demo")
        )

    records = query.order_by(SOSRecord.created_at.desc()).all()
    results = []
    for r in records:
        results.append(SOSRecordResponse(
            id=r.id,
            user_id=r.user_id,
            user_name=r.user.full_name if r.user else "Guest SOS Activation",
            user_phone=r.user.phone if r.user else "N/A",
            latitude=r.latitude,
            longitude=r.longitude,
            location_address=r.location_address,
            status=r.status,
            emergency_type=r.emergency_type,
            sms_status=r.sms_status,
            session_id=r.session_id,
            created_at=r.created_at
        ))
    return results

@router.get("/recordings", response_model=List[RecordingResponse])
def get_all_recordings(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Authorized view of all audio recordings across users."""
    recs = db.query(Recording).order_by(Recording.created_at.desc()).all()
    results = []
    for r in recs:
        results.append(RecordingResponse(
            id=r.id,
            user_id=r.user_id,
            sos_id=r.sos_id,
            file_name=r.file_name,
            duration=r.duration,
            file_size=r.file_size,
            mime_type=r.mime_type,
            audio_url=f"/api/recordings/{r.id}/file",
            created_at=r.created_at
        ))
    return results

@router.get("/volunteers", response_model=List[VolunteerResponse])
def get_all_volunteers(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all registered volunteers including pending applications."""
    volunteers = db.query(Volunteer).order_by(Volunteer.created_at.desc()).all()
    results = []
    for v in volunteers:
        results.append(VolunteerResponse(
            id=v.id,
            name=v.name,
            phone=v.phone,
            area=v.area,
            latitude=v.latitude,
            longitude=v.longitude,
            is_approved=v.is_approved,
            is_available=v.is_available,
            created_at=v.created_at
        ))
    return results

@router.patch("/volunteers/{volunteer_id}/approve", response_model=VolunteerResponse)
def approve_volunteer(
    volunteer_id: int,
    approval_in: VolunteerApproval,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Approve or reject a safety volunteer application."""
    vol = db.query(Volunteer).filter(Volunteer.id == volunteer_id).first()
    if not vol:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found.")

    vol.is_approved = approval_in.is_approved
    if approval_in.is_available is not None:
        vol.is_available = approval_in.is_available

    db.commit()
    db.refresh(vol)

    return VolunteerResponse(
        id=vol.id,
        name=vol.name,
        phone=vol.phone,
        area=vol.area,
        latitude=vol.latitude,
        longitude=vol.longitude,
        is_approved=vol.is_approved,
        is_available=vol.is_available,
        created_at=vol.created_at
    )

@router.post("/seed-demo")
def seed_demo_data(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Seed sample users, emergency contacts, volunteers, and SOS records for demonstration."""
    from backend.seed import seed_database
    seed_database(db)
    return {"message": "Demo data successfully seeded for local presentation."}
