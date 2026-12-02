from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User, EmergencyContact, ContactVerification
from backend.schemas.contact import (
    ContactCreate,
    ContactUpdate,
    ContactResponse,
    ContactSendOTPResponse,
    ContactVerifyOTP,
    ContactVerifyResponse
)
from backend.services.auth_service import generate_otp, hash_otp, verify_otp
from backend.services.sms_service import SMSService
from backend.dependencies import get_current_user, rate_limiter
from backend.config import settings

router = APIRouter(prefix="/contacts", tags=["Emergency Contacts"])

@router.get("", response_model=List[ContactResponse])
def get_contacts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List all emergency contacts belonging to current user."""
    return db.query(EmergencyContact).filter(EmergencyContact.user_id == current_user.id).order_by(EmergencyContact.id.asc()).all()

@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
def create_contact(
    contact_in: ContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Add a new emergency contact for current user."""
    # Prevent duplicate phone for this user
    duplicate = db.query(EmergencyContact).filter(
        EmergencyContact.user_id == current_user.id,
        EmergencyContact.phone == contact_in.phone.strip()
    ).first()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An emergency contact with this phone number already exists in your list."
        )

    contact = EmergencyContact(
        user_id=current_user.id,
        name=contact_in.name.strip(),
        phone=contact_in.phone.strip(),
        relationship=contact_in.relationship.strip(),
        is_verified=False
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact

@router.put("/{contact_id}", response_model=ContactResponse)
def update_contact(
    contact_id: int,
    contact_in: ContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update contact details. If phone is changed, verification status resets to False."""
    contact = db.query(EmergencyContact).filter(
        EmergencyContact.id == contact_id,
        EmergencyContact.user_id == current_user.id
    ).first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")

    if contact_in.name:
        contact.name = contact_in.name.strip()
    if contact_in.relationship:
        contact.relationship = contact_in.relationship.strip()
    if contact_in.phone and contact_in.phone.strip() != contact.phone:
        # Check duplicate
        exists = db.query(EmergencyContact).filter(
            EmergencyContact.user_id == current_user.id,
            EmergencyContact.phone == contact_in.phone.strip(),
            EmergencyContact.id != contact.id
        ).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Another contact already has this phone number.")
        contact.phone = contact_in.phone.strip()
        contact.is_verified = False # Reset verification on phone change

    db.commit()
    db.refresh(contact)
    return contact

@router.delete("/{contact_id}")
def delete_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove an emergency contact."""
    contact = db.query(EmergencyContact).filter(
        EmergencyContact.id == contact_id,
        EmergencyContact.user_id == current_user.id
    ).first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")

    db.delete(contact)
    db.commit()
    return {"message": "Emergency contact deleted successfully.", "id": contact_id}

@router.post("/{contact_id}/send-otp", response_model=ContactSendOTPResponse, dependencies=[Depends(rate_limiter(10, 60))])
def send_contact_otp(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate and dispatch a 6-digit verification code to the contact's phone."""
    contact = db.query(EmergencyContact).filter(
        EmergencyContact.id == contact_id,
        EmergencyContact.user_id == current_user.id
    ).first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")

    if contact.is_verified:
        return {
            "message": "This contact is already verified.",
            "contact_id": contact.id,
            "expires_in_minutes": 0,
            "mock_otp": None
        }

    # Generate OTP
    otp = generate_otp(6)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    verification = ContactVerification(
        contact_id=contact.id,
        otp_hash=hash_otp(otp),
        expires_at=expires_at,
        attempts=0
    )
    db.add(verification)
    db.commit()

    # Send SMS via SMSService
    SMSService.send_contact_otp(to_phone=contact.phone, contact_name=contact.name, otp=otp)

    # In local DEMO_MODE, return mock_otp in response so reviewers can verify seamlessly
    mock_otp = otp if settings.DEMO_MODE else None

    return {
        "message": f"Verification OTP sent to {contact.phone}.",
        "contact_id": contact.id,
        "expires_in_minutes": 10,
        "mock_otp": mock_otp
    }

@router.post("/{contact_id}/verify-otp", response_model=ContactVerifyResponse)
def verify_contact_otp(
    contact_id: int,
    verify_in: ContactVerifyOTP,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Verify submitted OTP code and mark contact verified."""
    contact = db.query(EmergencyContact).filter(
        EmergencyContact.id == contact_id,
        EmergencyContact.user_id == current_user.id
    ).first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")

    # Find latest unverified verification entry
    verification = (
        db.query(ContactVerification)
        .filter(
            ContactVerification.contact_id == contact.id,
            ContactVerification.verified_at == None
        )
        .order_by(ContactVerification.created_at.desc())
        .first()
    )

    if not verification:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending verification request found. Please request a new OTP."
        )

    # Check expiration
    now_utc = datetime.now(timezone.utc)
    # Ensure tz-awareness compatibility
    exp = verification.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)

    if now_utc > exp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification OTP has expired. Please request a fresh OTP."
        )

    # Check attempt limit
    if verification.attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect attempts. Please request a new OTP."
        )

    # Verify
    if not verify_otp(verify_in.otp.strip(), verification.otp_hash):
        verification.attempts += 1
        db.commit()
        remaining = 5 - verification.attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incorrect OTP. {remaining} attempt(s) remaining."
        )

    # Success
    verification.verified_at = now_utc
    contact.is_verified = True
    db.commit()

    return {
        "message": f"Contact '{contact.name}' successfully verified! They will now receive your SOS alerts.",
        "contact_id": contact.id,
        "is_verified": True
    }
