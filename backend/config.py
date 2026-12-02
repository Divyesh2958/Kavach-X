import os
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "KAVACH-X Emergency Response Platform"
    VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api"

    # Database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/kavach_x"
    SQLITE_FALLBACK_URL: str = "sqlite:///./kavach_x.db"

    # Security
    SECRET_KEY: str = "kavach_x_secure_session_secret_key_change_in_production_2026"
    JWT_SECRET_KEY: str = "kavach_x_jwt_secret_key_change_in_production_2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440 # 24 hours

    # Twilio SMS API
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_PHONE_NUMBER: Optional[str] = None

    # Mapping
    GOOGLE_MAPS_API_KEY: Optional[str] = None

    # Official data.gov.in / NCRB integration. Disabled until credentials,
    # resource ID, and verified source-field mappings are provided.
    DATA_GOV_API_KEY: Optional[str] = None
    NCRB_RESOURCE_ID: Optional[str] = None
    NCRB_API_BASE_URL: str = "https://api.data.gov.in/resource"
    NCRB_API_ENABLED: bool = False
    NCRB_DATA_YEAR: Optional[int] = None
    NCRB_DATASET_TITLE: Optional[str] = None
    NCRB_FIELD_MAPPING: Optional[str] = None

    # Demo Mode & Session Isolation
    DEMO_MODE: bool = True
    APP_SESSION_ID: str = "kavach-local-demo-session"

    # Default Admin Credentials
    ADMIN_EMAIL: str = "admin@kavach.org"
    ADMIN_PASSWORD: str = "AdminSecurePass@2026"
    ADMIN_NAME: str = "Kavach Administrator"
    ADMIN_PHONE: str = "+919876543210"

    # Uploads
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads", "recordings")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()
