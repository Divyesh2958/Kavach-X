import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from backend.config import settings
from backend.database import init_db, SessionLocal
from backend.seed import seed_database
from backend.services.sms_service import SMSService
from backend.routes import (
    auth_router,
    users_router,
    contacts_router,
    sos_router,
    recordings_router,
    location_router,
    volunteers_router,
    admin_router,
    crime_router,
    support_router,
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("kavach")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup sequence
    logger.info("Initializing KAVACH-X Emergency Platform...")
    init_db()
    
    # Auto-seed admin and baseline demo dataset
    db = SessionLocal()
    try:
        seed_database(db)
    except Exception as e:
        logger.warning(f"Demo seeding notice: {e}")
    finally:
        db.close()

    # Log integrations status
    twilio_active = SMSService.is_twilio_configured()
    maps_active = bool(settings.GOOGLE_MAPS_API_KEY and "your_" not in settings.GOOGLE_MAPS_API_KEY.lower())
    logger.info(f"Twilio SMS Gateway: {'[CONNECTED]' if twilio_active else '[SIMULATION MODE - Set TWILIO_* in .env]'}")
    logger.info(f"Google Maps Service: {'[ACTIVE]' if maps_active else '[LEAFLET/OSM MODE]'}")
    logger.info(f"Demo Session Isolation ID: {settings.APP_SESSION_ID}")
    
    yield
    # Shutdown sequence
    logger.info("Shutting down KAVACH-X services.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Emergency Response & Personal Safety Web Application Backend API",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allows local file://, localhost, live server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers under /api
app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(contacts_router, prefix="/api")
app.include_router(sos_router, prefix="/api")
app.include_router(recordings_router, prefix="/api")
app.include_router(location_router, prefix="/api")
app.include_router(volunteers_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(crime_router, prefix="/api/v1")
app.include_router(support_router, prefix="/api/v1")

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": "KAVACH-X V2",
        "version": settings.VERSION,
        "demo_mode": settings.DEMO_MODE,
        "session_id": settings.APP_SESSION_ID
    }

@app.get("/api/system/status")
def system_status():
    return {
        "app_name": "KAVACH-X Emergency Response Platform",
        "version": settings.VERSION,
        "demo_mode": settings.DEMO_MODE,
        "session_id": settings.APP_SESSION_ID,
        "integrations": {
            "sms_service": {
                "configured": SMSService.is_twilio_configured(),
                "provider": "Twilio REST API" if SMSService.is_twilio_configured() else "Local SMS Simulator"
            },
            "mapping_service": {
                "google_maps_configured": bool(settings.GOOGLE_MAPS_API_KEY and "your_" not in settings.GOOGLE_MAPS_API_KEY.lower()),
                "osm_overpass_active": True,
                "provider": "Google Maps Platform" if (settings.GOOGLE_MAPS_API_KEY and "your_" not in settings.GOOGLE_MAPS_API_KEY.lower()) else "OpenStreetMap & Leaflet"
            }
        }
    }

# Mount Frontend static files
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/frontend", StaticFiles(directory=frontend_dir), name="frontend")

    # Serve index.html at root
    @app.get("/")
    def serve_index():
        return FileResponse(os.path.join(frontend_dir, "index.html"))

    @app.get("/login")
    def serve_login():
        return FileResponse(os.path.join(frontend_dir, "login.html"))

    @app.get("/register")
    def serve_register():
        return FileResponse(os.path.join(frontend_dir, "register.html"))

    @app.get("/dashboard")
    def serve_dashboard():
        return FileResponse(os.path.join(frontend_dir, "dashboard.html"))

    @app.get("/admin")
    def serve_admin():
        return FileResponse(os.path.join(frontend_dir, "admin.html"))

    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend_root")
