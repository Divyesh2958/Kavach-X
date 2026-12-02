import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from backend.models import User, EmergencyContact, ContactVerification, SOSRecord, Volunteer
from backend.services.auth_service import hash_password, hash_otp
from backend.config import settings

logger = logging.getLogger("kavach.seed")

def seed_database(db: Session):
    """Seed comprehensive demo dataset for project presentation."""
    # 1. Ensure Admin Account
    admin = db.query(User).filter(User.email == settings.ADMIN_EMAIL.lower()).first()
    if not admin:
        admin = User(
            full_name=settings.ADMIN_NAME,
            email=settings.ADMIN_EMAIL.lower(),
            phone=settings.ADMIN_PHONE,
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            role="admin"
        )
        db.add(admin)
        db.commit()
        logger.info(f"Admin account created: {admin.email}")
    else:
        # Ensure role is admin
        if admin.role != "admin":
            admin.role = "admin"
            db.commit()

    # 2. Seed Demo Normal User
    demo_user = db.query(User).filter(User.email == "priya.sharma@example.com").first()
    if not demo_user:
        demo_user = User(
            full_name="Priya Sharma",
            email="priya.sharma@example.com",
            phone="+919811223344",
            password_hash=hash_password("PriyaPass@123"),
            role="user"
        )
        db.add(demo_user)
        db.commit()
        db.refresh(demo_user)

        # Emergency Contacts for Priya
        c1 = EmergencyContact(
            user_id=demo_user.id,
            name="Rohit Sharma (Brother)",
            phone="+919811223355",
            relationship="Sibling",
            is_verified=True
        )
        c2 = EmergencyContact(
            user_id=demo_user.id,
            name="Anjali Verma (Roommate)",
            phone="+919811223366",
            relationship="Friend",
            is_verified=True
        )
        c3 = EmergencyContact(
            user_id=demo_user.id,
            name="Sunita Sharma (Mother)",
            phone="+919811223377",
            relationship="Parent",
            is_verified=False # Pending OTP verification
        )
        db.add_all([c1, c2, c3])
        db.commit()

        # Seed verification entry for Sunita
        v_sunita = ContactVerification(
            contact_id=c3.id,
            otp_hash=hash_otp("123456"),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            attempts=0
        )
        db.add(v_sunita)
        db.commit()

    # 3. Seed Volunteers
    sample_volunteers = [
        {"name": "Aarav Patel", "phone": "+919820011223", "area": "Sector 14 Metro Corridor", "lat": 28.6139, "lng": 77.2090, "approved": True, "available": True},
        {"name": "Sneha Kulkarni", "phone": "+919820011224", "area": "University North Campus", "lat": 28.6850, "lng": 77.2100, "approved": True, "available": True},
        {"name": "Vikram Singh", "phone": "+919820011225", "area": "City Tech Park East", "lat": 28.5355, "lng": 77.3910, "approved": True, "available": True},
        {"name": "Kavita Reddy", "phone": "+919820011226", "area": "South Extension Market", "lat": 28.5700, "lng": 77.2200, "approved": False, "available": True}, # Pending approval
    ]

    for sv in sample_volunteers:
        existing = db.query(Volunteer).filter(Volunteer.phone == sv["phone"]).first()
        if not existing:
            v = Volunteer(
                name=sv["name"],
                phone=sv["phone"],
                area=sv["area"],
                latitude=sv["lat"],
                longitude=sv["lng"],
                is_approved=sv["approved"],
                is_available=sv["available"]
            )
            db.add(v)
    db.commit()

    # 4. Seed Demonstration SOS Incidents
    if demo_user:
        existing_sos = db.query(SOSRecord).filter(SOSRecord.user_id == demo_user.id).first()
        if not existing_sos:
            sos1 = SOSRecord(
                user_id=demo_user.id,
                latitude=28.6139,
                longitude=77.2090,
                location_address="Connaught Place Inner Circle, Near Central Metro Gate 2",
                status="ACTIVE",
                session_id=settings.APP_SESSION_ID,
                sms_status='{"dispatched_count": 2, "status": "DELIVERED", "provider": "Twilio"}',
                emergency_type="UNSAFE_FOLLOWED",
                notes="User activated SOS while walking home from library; 2 verified contacts alerted."
            )
            sos2 = SOSRecord(
                user_id=demo_user.id,
                latitude=28.6304,
                longitude=77.2177,
                location_address="Barakhamba Road Transit Point",
                status="RESOLVED",
                session_id="seed_demo",
                sms_status='{"dispatched_count": 2, "status": "DELIVERED", "provider": "Twilio"}',
                emergency_type="GENERAL_SOS",
                notes="Resolved safely with local patrol support."
            )
            db.add_all([sos1, sos2])
            db.commit()
    logger.info("Demo data seeding completed.")
