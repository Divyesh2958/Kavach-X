import argparse
import sys
from backend.database import SessionLocal, init_db
from backend.models import User
from backend.services.auth_service import hash_password
from backend.config import settings

def main():
    parser = argparse.ArgumentParser(description="Create or reset an administrator account for KAVACH-X.")
    parser.add_argument("--email", default=settings.ADMIN_EMAIL, help="Admin email address")
    parser.add_argument("--password", default=settings.ADMIN_PASSWORD, help="Admin secure password")
    parser.add_argument("--name", default=settings.ADMIN_NAME, help="Admin full name")
    parser.add_argument("--phone", default=settings.ADMIN_PHONE, help="Admin phone number")

    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        email = args.email.lower().strip()
        admin = db.query(User).filter(User.email == email).first()
        if admin:
            admin.full_name = args.name.strip()
            admin.phone = args.phone.strip()
            admin.password_hash = hash_password(args.password)
            admin.role = "admin"
            print(f"[OK] Existing account '{email}' updated and elevated to Admin.")
        else:
            admin = User(
                full_name=args.name.strip(),
                email=email,
                phone=args.phone.strip(),
                password_hash=hash_password(args.password),
                role="admin"
            )
            db.add(admin)
            print(f"[OK] New Administrator account '{email}' created successfully.")
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Failed to create admin: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
