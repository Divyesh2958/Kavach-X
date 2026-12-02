from typing import List, Optional
from fastapi import APIRouter, Query, HTTPException, status
from backend.services.location_service import LocationService

router = APIRouter(prefix="/location", tags=["Location & Safe Routes"])

@router.get("/police-stations")
def get_police_stations(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude"),
    lng: float = Query(..., ge=-180.0, le=180.0, description="Longitude"),
    radius: float = Query(10.0, ge=1.0, le=50.0, description="Search radius in kilometers")
):
    """
    Discover verified nearby police stations and emergency assistance units
    using OpenStreetMap Overpass with fallback to regional safety registry.
    """
    stations = LocationService.get_nearby_police_stations(latitude=lat, longitude=lng, radius_km=radius)
    return {
        "status": "success",
        "origin": {"latitude": lat, "longitude": lng},
        "count": len(stations),
        "police_stations": stations
    }

@router.get("/routes")
def get_safe_routes(
    origin_lat: float = Query(..., ge=-90.0, le=90.0),
    origin_lng: float = Query(..., ge=-180.0, le=180.0),
    destination: str = Query(..., min_length=2, max_length=150),
    dest_lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    dest_lng: Optional[float] = Query(None, ge=-180.0, le=180.0)
):
    """
    Calculate safety-oriented navigation routes between origin and destination,
    highlighting well-lit corridors and police station checkpoints.
    """
    route_info = LocationService.calculate_safe_routes(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        destination_name=destination,
        dest_lat=dest_lat,
        dest_lng=dest_lng
    )
    return route_info
