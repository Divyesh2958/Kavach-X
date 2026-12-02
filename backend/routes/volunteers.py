from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Volunteer
from backend.schemas.volunteer import VolunteerRegister, VolunteerResponse
from backend.services.location_service import haversine_distance
from backend.dependencies import rate_limiter

router = APIRouter(prefix="/volunteers", tags=["Volunteers"])

@router.get("/nearby", response_model=List[VolunteerResponse])
def get_nearby_volunteers(
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lng: Optional[float] = Query(None, ge=-180.0, le=180.0),
    radius_km: float = Query(50.0, ge=1.0, le=500.0),
    area: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db)
):
    """
    Public directory: Returns ONLY approved and active safety volunteers.
    Calculates proximity distance when user coordinates are provided.
    """
    query = db.query(Volunteer).filter(
        Volunteer.is_approved == True,
        Volunteer.is_available == True
    )

    if area:
        query = query.filter(Volunteer.area.ilike(f"%{area.strip()}%"))

    volunteers = query.all()
    results = []

    for v in volunteers:
        dist = None
        if lat is not None and lng is not None:
            if v.latitude is None or v.longitude is None:
                continue
            dist = haversine_distance(lat, lng, v.latitude, v.longitude)
            if dist > radius_km:
                continue

        results.append(VolunteerResponse(
            id=v.id,
            name=v.name,
            phone=v.phone,
            area=v.area,
            latitude=v.latitude,
            longitude=v.longitude,
            is_approved=v.is_approved,
            is_available=v.is_available,
            distance_km=dist,
            created_at=v.created_at
        ))

    if lat is not None and lng is not None:
        results.sort(key=lambda x: (x.distance_km is None, x.distance_km or 9999))

    return results

@router.post("/register", response_model=VolunteerResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limiter(10, 60))])
def register_volunteer(
    vol_in: VolunteerRegister,
    db: Session = Depends(get_db)
):
    """
    Volunteer Registration:
    Submits application for public safety volunteer network.
    New volunteers must be reviewed and approved by an administrator before appearing publicly.
    """
    # Check phone duplicate
    exists = db.query(Volunteer).filter(Volunteer.phone == vol_in.phone.strip()).first()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A volunteer application with this mobile phone number has already been registered."
        )

    vol = Volunteer(
        name=vol_in.name.strip(),
        phone=vol_in.phone.strip(),
        area=vol_in.area.strip(),
        latitude=vol_in.latitude,
        longitude=vol_in.longitude,
        is_approved=False,
        is_available=True
    )
    db.add(vol)
    db.commit()
    db.refresh(vol)

    return vol
