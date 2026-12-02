from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import timedelta
from backend.database import get_db
from backend.models import User, EmergencyContact
from backend.schemas.auth import UserRegister, UserLogin, UserProfileUpdate, Token, UserResponse
from backend.services.auth_service import hash_password, verify_password, create_access_token
from backend.dependencies import get_current_user, rate_limiter

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limiter(15, 60))])
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """Register a new user account with optional initial emergency contacts."""
    # Check email duplicate
    existing_email = db.query(User).filter(User.email == user_in.email.lower().strip()).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists."
        )

    # Check phone duplicate
    existing_phone = db.query(User).filter(User.phone == user_in.phone.strip()).first()
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this mobile phone number already exists."
        )

    # Create user
    new_user = User(
        full_name=user_in.full_name.strip(),
        email=user_in.email.lower().strip(),
        phone=user_in.phone.strip(),
        password_hash=hash_password(user_in.password),
        role="user"
    )
    db.add(new_user)
    db.flush() # obtain new_user.id

    # Add initial contacts if provided
    if user_in.emergency_contacts:
        for c in user_in.emergency_contacts:
            contact = EmergencyContact(
                user_id=new_user.id,
                name=c.name.strip(),
                phone=c.phone.strip(),
                relationship=c.relationship.strip(),
                is_verified=False
            )
            db.add(contact)

    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/login", response_model=Token, dependencies=[Depends(rate_limiter(20, 60))])
def login(login_in: UserLogin, db: Session = Depends(get_db)):
    """Authenticate with email and password and return a JWT access token."""
    user = db.query(User).filter(User.email == login_in.email.lower().strip()).first()
    if not user or not verify_password(login_in.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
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

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get profile of current authenticated user."""
    return current_user

@router.put("/me", response_model=UserResponse)
def update_me(
    update_in: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update profile information or password of current user."""
    if update_in.full_name:
        current_user.full_name = update_in.full_name.strip()
    if update_in.phone:
        # Check uniqueness if phone changed
        if update_in.phone.strip() != current_user.phone:
            exists = db.query(User).filter(User.phone == update_in.phone.strip(), User.id != current_user.id).first()
            if exists:
                raise HTTPException(status_code=400, detail="Phone number is already associated with another account.")
            current_user.phone = update_in.phone.strip()
    if update_in.password:
        current_user.password_hash = hash_password(update_in.password)

    db.commit()
    db.refresh(current_user)
    return current_user
