from backend.routes.auth import router as auth_router
from backend.routes.users import router as users_router
from backend.routes.contacts import router as contacts_router
from backend.routes.sos import router as sos_router
from backend.routes.recordings import router as recordings_router
from backend.routes.location import router as location_router
from backend.routes.volunteers import router as volunteers_router
from backend.routes.admin import router as admin_router
from backend.routes.crime import router as crime_router
from backend.routes.support import router as support_router

__all__ = [
    "auth_router",
    "users_router",
    "contacts_router",
    "sos_router",
    "recordings_router",
    "location_router",
    "volunteers_router",
    "admin_router",
    "crime_router",
    "support_router",
]
