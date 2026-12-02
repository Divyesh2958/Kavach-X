import logging
import os
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import settings

logger = logging.getLogger("kavach.database")

Base = declarative_base()
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def create_sqlite_engine(db_url: str) -> Engine:
    url = make_url(db_url)
    if url.database and url.database != ":memory:" and not os.path.isabs(url.database):
        url = url.set(database=os.path.normpath(os.path.join(PROJECT_ROOT, url.database)))

    return create_engine(url, connect_args={"check_same_thread": False})

def get_engine():
    db_url = settings.DATABASE_URL
    # Normalize postgresql:// to postgresql+psycopg2://
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    
    try:
        if db_url.startswith("postgresql"):
            # Test quick connection to PostgreSQL
            engine = create_engine(
                db_url,
                pool_pre_ping=True,
                pool_size=10,
                max_overflow=20,
                connect_args={"connect_timeout": 3}
            )
            # Try connecting to test viability
            with engine.connect() as conn:
                logger.info("Successfully connected to PostgreSQL database.")
            return engine
        elif db_url.startswith("sqlite"):
            return create_sqlite_engine(db_url)
        else:
            return create_engine(db_url)
    except Exception as exc:
        logger.warning(
            f"Could not connect to configured database at {db_url}: {exc}. "
            f"Falling back to local SQLite database at {settings.SQLITE_FALLBACK_URL} for local demo mode."
        )
        return create_sqlite_engine(settings.SQLITE_FALLBACK_URL)

engine = get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    from backend.models import (
        User,
        EmergencyContact,
        ContactVerification,
        SOSRecord,
        Recording,
        Volunteer,
        SupportMessage,
    )
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized successfully.")
