from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_admin
from backend.models import (
    CrimeCategory,
    CrimeDataSource,
    CrimeGeographicArea,
    CrimeImportBatch,
    CrimeStatistic,
    User,
)
from backend.schemas.crime import (
    CrimeAreaResponse,
    CrimeCoverageResponse,
    CrimeImportBatchResponse,
    CrimeSourceResponse,
    CrimeStatisticResponse,
    CrimeStatisticsPage,
    CrimeStatusResponse,
    CrimeSyncResponse,
)
from backend.services.ncrb_service import (
    NCRBIntegrationError,
    NCRBNotConfiguredError,
    NCRBService,
    ncrb_service,
)

router = APIRouter(tags=["Official NCRB Crime Statistics"])

LIMITATIONS = [
    "Statistics describe only the geographic unit and reporting year supplied by the official dataset.",
    "Area-wide totals are not road-level or route-level risk measurements.",
    "KAVACH-X does not derive or display route safety scores from crime statistics.",
    "Crime classifications are retained as published; IPC and BNS categories are not assumed comparable.",
]


@router.get("/crime/status", response_model=CrimeStatusResponse)
def get_crime_integration_status(db: Session = Depends(get_db)):
    gaps = NCRBService.configuration_gaps()
    mapping_error = None
    if settings.NCRB_API_ENABLED and "NCRB_FIELD_MAPPING" not in gaps:
        try:
            NCRBService.field_mapping()
        except NCRBNotConfiguredError as exc:
            mapping_error = str(exc)
            gaps.append("NCRB_FIELD_MAPPING (invalid)")

    sources = db.query(CrimeDataSource)
    if settings.NCRB_RESOURCE_ID:
        sources = sources.filter(CrimeDataSource.resource_id == settings.NCRB_RESOURCE_ID.strip())
    source_rows = sources.all()
    last_success = max(
        (source.last_successful_sync for source in source_rows if source.last_successful_sync),
        default=None,
    )
    latest_batch_query = db.query(CrimeImportBatch)
    if settings.NCRB_RESOURCE_ID:
        latest_batch_query = latest_batch_query.filter(
            CrimeImportBatch.resource_id == settings.NCRB_RESOURCE_ID.strip()
        )
    latest_batch = latest_batch_query.order_by(CrimeImportBatch.started_at.desc()).first()
    data_available = any(
        db.query(CrimeStatistic.id).filter(CrimeStatistic.source_id == source.id).first()
        for source in source_rows
    )
    configured = not gaps

    if not settings.NCRB_API_ENABLED:
        state = "disabled"
    elif not configured:
        state = "not_configured"
    elif latest_batch and latest_batch.status == "failed":
        state = "sync_failed"
    elif last_success:
        state = "available"
    else:
        state = "configured_not_synced"

    if mapping_error:
        message = mapping_error
    elif not settings.NCRB_API_ENABLED:
        message = "Official NCRB crime statistics are not configured yet."
    elif gaps:
        message = "NCRB integration configuration is incomplete: " + ", ".join(gaps)
    elif state == "available":
        message = "Official dataset records are available from the last successful synchronization."
    elif state == "sync_failed" and data_available:
        message = "The latest synchronization failed; previously synchronized official records remain available."
    elif state == "sync_failed":
        message = "The latest synchronization failed and no official records are available."
    else:
        message = "NCRB integration is configured but has not successfully synchronized data."

    return {
        "enabled": settings.NCRB_API_ENABLED,
        "configured": configured,
        "operational": bool(configured and last_success and state != "sync_failed"),
        "data_available": data_available,
        "state": state,
        "missing_configuration": gaps,
        "last_successful_sync": last_success,
        "last_import_status": latest_batch.status if latest_batch else None,
        "message": message,
    }


@router.get("/crime/statistics", response_model=CrimeStatisticsPage)
def get_crime_statistics(
    area_id: Optional[int] = Query(None, ge=1),
    year: Optional[int] = Query(None, ge=1900, le=2200),
    category_id: Optional[int] = Query(None, ge=1),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = (
        db.query(CrimeStatistic, CrimeGeographicArea, CrimeCategory, CrimeDataSource)
        .join(CrimeGeographicArea, CrimeStatistic.area_id == CrimeGeographicArea.id)
        .outerjoin(CrimeCategory, CrimeStatistic.category_id == CrimeCategory.id)
        .join(CrimeDataSource, CrimeStatistic.source_id == CrimeDataSource.id)
    )
    if area_id is not None:
        query = query.filter(CrimeStatistic.area_id == area_id)
    if year is not None:
        query = query.filter(CrimeStatistic.reporting_year == year)
    if category_id is not None:
        query = query.filter(CrimeStatistic.category_id == category_id)

    total = query.count()
    rows = (
        query.order_by(CrimeStatistic.reporting_year.desc(), CrimeStatistic.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    records = []
    for statistic, area, category, source in rows:
        records.append({
            "id": statistic.id,
            "area_id": area.id,
            "area_name": area.area_name,
            "area_type": area.area_type,
            "state": area.state,
            "official_area_code": area.official_code,
            "category_id": category.id if category else None,
            "category_name": category.category_name if category else None,
            "category_code": category.official_code if category else None,
            "legal_framework": category.applicable_legal_framework if category else None,
            "source_id": source.id,
            "organization": source.organization,
            "dataset_title": source.dataset_title,
            "source_url": source.source_url,
            "reporting_year": statistic.reporting_year,
            "registered_cases": statistic.registered_cases,
            "official_crime_rate": statistic.official_crime_rate,
            "population_denominator": statistic.population_denominator,
            "geographic_level": statistic.geographic_level,
            "source_fields": statistic.source_fields,
            "retrieved_at": statistic.retrieved_at,
        })
    return {"records": records, "total": total, "limit": limit, "offset": offset}


@router.get("/crime/areas", response_model=List[CrimeAreaResponse])
def get_crime_areas(
    area_type: Optional[str] = Query(None, max_length=80),
    state: Optional[str] = Query(None, max_length=150),
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(CrimeGeographicArea)
    if area_type:
        query = query.filter(CrimeGeographicArea.area_type == area_type)
    if state:
        query = query.filter(CrimeGeographicArea.state.ilike(f"%{state.strip()}%"))
    areas = (
        query.order_by(
            CrimeGeographicArea.state,
            CrimeGeographicArea.area_type,
            CrimeGeographicArea.area_name,
        )
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": area.id,
            "area_name": area.area_name,
            "area_type": area.area_type,
            "state": area.state,
            "official_code": area.official_code,
            "parent_id": area.parent_id,
        }
        for area in areas
    ]


@router.get("/crime/sources", response_model=List[CrimeSourceResponse])
def get_crime_sources(db: Session = Depends(get_db)):
    sources = (
        db.query(CrimeDataSource)
        .order_by(CrimeDataSource.retrieved_at.desc())
        .all()
    )
    return [
        {
            "id": source.id,
            "organization": source.organization,
            "dataset_title": source.dataset_title,
            "publication_year": source.publication_year,
            "source_url": source.source_url,
            "resource_id": source.resource_id,
            "retrieved_at": source.retrieved_at,
            "last_successful_sync": source.last_successful_sync,
            "dataset_metadata": source.dataset_metadata,
        }
        for source in sources
    ]


@router.get("/crime/coverage", response_model=CrimeCoverageResponse)
def get_crime_coverage(db: Session = Depends(get_db)):
    years = [
        row[0]
        for row in db.query(CrimeStatistic.reporting_year)
        .distinct()
        .order_by(CrimeStatistic.reporting_year)
        .all()
    ]
    levels = [
        row[0]
        for row in db.query(CrimeStatistic.geographic_level)
        .filter(CrimeStatistic.geographic_level.isnot(None))
        .distinct()
        .order_by(CrimeStatistic.geographic_level)
        .all()
    ]
    area_count = db.query(func.count(CrimeGeographicArea.id)).scalar() or 0
    statistic_count = db.query(func.count(CrimeStatistic.id)).scalar() or 0
    if not statistic_count:
        description = "No official NCRB statistics have been synchronized."
    else:
        year_range = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
        levels_text = ", ".join(levels) if levels else "source level not specified"
        description = f"Imported source records cover reporting year(s) {year_range} at {levels_text} level(s)."
    return {
        "years": years,
        "geographic_levels": levels,
        "area_count": area_count,
        "statistic_count": statistic_count,
        "coverage_description": description,
        "limitations": LIMITATIONS,
    }


@router.post(
    "/admin/crime/sync",
    response_model=CrimeSyncResponse,
    status_code=status.HTTP_200_OK,
)
def synchronize_crime_statistics(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        batch = ncrb_service.synchronize(db)
    except NCRBIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return {
        "batch_id": batch.id,
        "resource_id": batch.resource_id,
        "status": batch.status,
        "records_processed": batch.records_processed,
        "records_inserted": batch.records_inserted,
        "records_updated": batch.records_updated,
        "records_rejected": batch.records_rejected,
        "started_at": batch.started_at,
        "completed_at": batch.completed_at,
    }


@router.get("/admin/crime/imports", response_model=List[CrimeImportBatchResponse])
def get_crime_import_history(
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    batches = (
        db.query(CrimeImportBatch)
        .order_by(CrimeImportBatch.started_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": batch.id,
            "resource_id": batch.resource_id,
            "status": batch.status,
            "records_processed": batch.records_processed,
            "records_inserted": batch.records_inserted,
            "records_updated": batch.records_updated,
            "records_rejected": batch.records_rejected,
            "started_at": batch.started_at,
            "completed_at": batch.completed_at,
            "error_details": batch.error_details,
        }
        for batch in batches
    ]
