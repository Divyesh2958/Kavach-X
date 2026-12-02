from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class CrimeAreaResponse(BaseModel):
    id: int
    area_name: str
    area_type: Optional[str]
    state: Optional[str]
    official_code: Optional[str]
    parent_id: Optional[int]


class CrimeSourceResponse(BaseModel):
    id: int
    organization: str
    dataset_title: Optional[str]
    publication_year: Optional[int]
    source_url: str
    resource_id: Optional[str]
    retrieved_at: Optional[datetime]
    last_successful_sync: Optional[datetime]
    dataset_metadata: Optional[Dict[str, Any]]


class CrimeStatisticResponse(BaseModel):
    id: int
    area_id: int
    area_name: str
    area_type: Optional[str]
    state: Optional[str]
    official_area_code: Optional[str]
    category_id: Optional[int]
    category_name: Optional[str]
    category_code: Optional[str]
    legal_framework: Optional[str]
    source_id: int
    organization: str
    dataset_title: Optional[str]
    source_url: str
    reporting_year: int
    registered_cases: Optional[int]
    official_crime_rate: Optional[float]
    population_denominator: Optional[int]
    geographic_level: Optional[str]
    source_fields: Dict[str, Any]
    retrieved_at: datetime


class CrimeStatisticsPage(BaseModel):
    records: List[CrimeStatisticResponse]
    total: int
    limit: int
    offset: int


class CrimeCoverageResponse(BaseModel):
    years: List[int]
    geographic_levels: List[str]
    area_count: int
    statistic_count: int
    coverage_description: str
    limitations: List[str]


class CrimeStatusResponse(BaseModel):
    enabled: bool
    configured: bool
    operational: bool
    data_available: bool
    state: str
    missing_configuration: List[str]
    last_successful_sync: Optional[datetime]
    last_import_status: Optional[str]
    message: str


class CrimeSyncResponse(BaseModel):
    batch_id: int
    resource_id: str
    status: str
    records_processed: int
    records_inserted: int
    records_updated: int
    records_rejected: int
    started_at: datetime
    completed_at: datetime


class CrimeImportBatchResponse(BaseModel):
    id: int
    resource_id: str
    status: str
    records_processed: int
    records_inserted: int
    records_updated: int
    records_rejected: int
    started_at: datetime
    completed_at: Optional[datetime]
    error_details: Optional[List[Dict[str, Any]]]
