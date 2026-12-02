import hashlib
import json
import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import requests
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import (
    CrimeCategory,
    CrimeDataSource,
    CrimeGeographicArea,
    CrimeImportBatch,
    CrimeStatistic,
)

logger = logging.getLogger("kavach.ncrb")

ORGANIZATION = "National Crime Records Bureau (NCRB)"
OFFICIAL_PORTAL_URL = "https://data.gov.in/"
DEFAULT_PAGE_SIZE = 100
MAX_RECORDS_PER_SYNC = 10000
REQUEST_TIMEOUT_SECONDS = 20


class NCRBIntegrationError(Exception):
    status_code = 502


class NCRBNotConfiguredError(NCRBIntegrationError):
    status_code = 503


class NCRBRateLimitError(NCRBIntegrationError):
    status_code = 429


class NCRBTimeoutError(NCRBIntegrationError):
    status_code = 504


class NCRBService:
    def __init__(self, http_get=None):
        self.http_get = http_get or requests.get

    @staticmethod
    def configuration_gaps() -> List[str]:
        missing = []
        if not settings.NCRB_API_ENABLED:
            missing.append("NCRB_API_ENABLED")
        if not settings.DATA_GOV_API_KEY or not settings.DATA_GOV_API_KEY.strip():
            missing.append("DATA_GOV_API_KEY")
        if not settings.NCRB_RESOURCE_ID or not settings.NCRB_RESOURCE_ID.strip():
            missing.append("NCRB_RESOURCE_ID")
        if not settings.NCRB_FIELD_MAPPING or not settings.NCRB_FIELD_MAPPING.strip():
            missing.append("NCRB_FIELD_MAPPING")
        return missing

    @classmethod
    def is_configured(cls) -> bool:
        return not cls.configuration_gaps()

    @staticmethod
    def field_mapping() -> Dict[str, Any]:
        raw_mapping = settings.NCRB_FIELD_MAPPING
        if not raw_mapping:
            raise NCRBNotConfiguredError("NCRB field mappings have not been configured.")

        try:
            mapping = json.loads(raw_mapping)
        except (TypeError, json.JSONDecodeError) as exc:
            raise NCRBNotConfiguredError("NCRB_FIELD_MAPPING must contain valid JSON.") from exc

        if not isinstance(mapping, dict):
            raise NCRBNotConfiguredError("NCRB_FIELD_MAPPING must be a JSON object.")

        allowed = {
            "area_name",
            "area_type",
            "state",
            "area_code",
            "parent_area_code",
            "reporting_year",
            "crime_category",
            "category_code",
            "legal_framework",
            "category_description",
            "registered_cases",
            "official_crime_rate",
            "population_denominator",
            "geographic_level",
            "record_key_fields",
        }
        unknown = set(mapping) - allowed
        if unknown:
            raise NCRBNotConfiguredError(
                "NCRB_FIELD_MAPPING contains unsupported logical fields: "
                + ", ".join(sorted(unknown))
            )

        for key, value in mapping.items():
            if key == "record_key_fields":
                if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
                    raise NCRBNotConfiguredError(
                        "NCRB_FIELD_MAPPING.record_key_fields must be a list of source field names."
                    )
            elif not isinstance(value, str) or not value.strip():
                raise NCRBNotConfiguredError(
                    f"NCRB_FIELD_MAPPING.{key} must name a source field."
                )

        if not mapping.get("area_name"):
            raise NCRBNotConfiguredError("NCRB_FIELD_MAPPING must map area_name.")
        if not mapping.get("reporting_year") and settings.NCRB_DATA_YEAR is None:
            raise NCRBNotConfiguredError(
                "Map reporting_year or configure NCRB_DATA_YEAR after verifying the resource."
            )
        return mapping

    def _resource_url(self) -> str:
        if not self.is_configured():
            raise NCRBNotConfiguredError(
                "NCRB integration is inactive. Configure its API key, resource ID, field mapping, and enabled flag."
            )

        parsed = urlparse(settings.NCRB_API_BASE_URL)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "api.data.gov.in"
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise NCRBNotConfiguredError(
                "NCRB_API_BASE_URL must use the official https://api.data.gov.in host."
            )
        resource_id = quote(settings.NCRB_RESOURCE_ID.strip(), safe="")
        return f"{settings.NCRB_API_BASE_URL.rstrip('/')}/{resource_id}"

    def fetch_page(self, limit: int, offset: int) -> Tuple[List[Dict[str, Any]], Optional[int], Dict[str, Any]]:
        url = self._resource_url()
        try:
            response = self.http_get(
                url,
                params={
                    "api-key": settings.DATA_GOV_API_KEY,
                    "format": "json",
                    "limit": limit,
                    "offset": offset,
                },
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.Timeout:
            raise NCRBTimeoutError("The official data.gov.in request timed out.") from None
        except requests.RequestException as exc:
            logger.warning("NCRB API connection failed (%s).", type(exc).__name__)
            raise NCRBIntegrationError("Could not connect to the official data.gov.in API.") from None

        if response.status_code == 429:
            raise NCRBRateLimitError("The official data.gov.in API rate limit was reached.")
        if response.status_code >= 400:
            raise NCRBIntegrationError(
                f"The official data.gov.in API returned HTTP {response.status_code}."
            )

        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise NCRBIntegrationError("The official data.gov.in API returned invalid JSON.") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise NCRBIntegrationError(
                "The API response does not contain the expected records list; verify the selected resource."
            )
        records = payload["records"]
        if not all(isinstance(record, dict) for record in records):
            raise NCRBIntegrationError("The API records list contains an unexpected non-object item.")
        if len(records) > limit:
            raise NCRBIntegrationError("The API returned more records than the requested page size.")

        total = payload.get("total")
        if total is not None:
            try:
                total = int(total)
            except (TypeError, ValueError) as exc:
                raise NCRBIntegrationError("The API response contains an invalid total record count.") from exc
            if total < 0:
                raise NCRBIntegrationError("The API response contains a negative total record count.")
        sensitive_metadata_keys = {"api-key", "api_key", "apikey", "token", "authorization"}
        metadata = {
            key: value for key, value in payload.items()
            if key != "records" and key.lower() not in sensitive_metadata_keys
        }
        return records, total, metadata

    def fetch_all_records(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        records = []
        metadata = {}
        limit = DEFAULT_PAGE_SIZE
        offset = 0

        while True:
            page, total, metadata = self.fetch_page(limit=limit, offset=offset)
            if len(records) + len(page) > MAX_RECORDS_PER_SYNC:
                raise NCRBIntegrationError(
                    f"The dataset exceeds the {MAX_RECORDS_PER_SYNC} record synchronization limit."
                )
            records.extend(page)
            offset += len(page)

            if not page:
                if total is not None and offset < total:
                    raise NCRBIntegrationError(
                        "The API pagination ended before its reported total record count."
                    )
                return records, metadata
            if total is not None and offset >= total:
                return records, metadata
            if total is None and len(page) < limit:
                return records, metadata

    @staticmethod
    def _get_source_value(record: Dict[str, Any], mapping: Dict[str, Any], logical_key: str) -> Any:
        field = mapping.get(logical_key)
        if not field:
            return None
        return record.get(field)

    @staticmethod
    def _optional_text(value: Any, label: str) -> Optional[str]:
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a string or integer source value.")
        if not isinstance(value, (str, int)):
            raise ValueError(f"{label} must be a string or integer source value.")
        normalized = str(value).strip()
        return normalized or None

    @staticmethod
    def _integer_value(value: Any, label: str, allow_null: bool = True) -> Optional[int]:
        if value is None or value == "":
            if allow_null:
                return None
            raise ValueError(f"{label} is missing.")
        if isinstance(value, bool):
            raise ValueError(f"{label} must be an integer.")
        if isinstance(value, int):
            result = value
        elif isinstance(value, str):
            normalized = value.replace(",", "").strip()
            if not normalized or not normalized.lstrip("-").isdigit():
                raise ValueError(f"{label} is not a valid integer.")
            result = int(normalized)
        else:
            raise ValueError(f"{label} must be an integer.")
        if result < 0:
            raise ValueError(f"{label} cannot be negative.")
        return result

    @staticmethod
    def _rate_value(value: Any) -> Optional[float]:
        if value is None or value == "":
            return None
        try:
            result = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("official_crime_rate is not numeric.") from exc
        if not math.isfinite(result) or result < 0:
            raise ValueError("official_crime_rate must be a finite non-negative number.")
        return result

    @classmethod
    def normalize_record(
        cls, record: Dict[str, Any], mapping: Dict[str, Any]
    ) -> Dict[str, Any]:
        area_name = cls._optional_text(
            cls._get_source_value(record, mapping, "area_name"), "area_name"
        )
        if not area_name:
            raise ValueError("Mapped area_name is missing or empty.")

        year_value = cls._get_source_value(record, mapping, "reporting_year")
        if year_value is None or year_value == "":
            year_value = settings.NCRB_DATA_YEAR
        year = cls._integer_value(year_value, "reporting_year", allow_null=False)
        current_year = datetime.now(timezone.utc).year
        if year < 1900 or year > current_year + 1:
            raise ValueError("reporting_year is outside the supported calendar range.")

        cases = cls._integer_value(
            cls._get_source_value(record, mapping, "registered_cases"),
            "registered_cases",
        )
        population = cls._integer_value(
            cls._get_source_value(record, mapping, "population_denominator"),
            "population_denominator",
        )
        rate = cls._rate_value(cls._get_source_value(record, mapping, "official_crime_rate"))

        category_name = cls._optional_text(
            cls._get_source_value(record, mapping, "crime_category"),
            "crime_category",
        )
        key_values = {
            "area_name": area_name,
            "area_type": cls._optional_text(
                cls._get_source_value(record, mapping, "area_type"), "area_type"
            ),
            "state": cls._optional_text(
                cls._get_source_value(record, mapping, "state"), "state"
            ),
            "area_code": cls._optional_text(
                cls._get_source_value(record, mapping, "area_code"), "area_code"
            ),
            "reporting_year": year,
            "crime_category": category_name,
            "category_code": cls._optional_text(
                cls._get_source_value(record, mapping, "category_code"), "category_code"
            ),
        }
        for source_field in mapping.get("record_key_fields", []):
            if source_field not in record:
                raise ValueError(f"Configured record key field '{source_field}' is missing.")

        additional_key_values = {
            source_field: record[source_field]
            for source_field in mapping.get("record_key_fields", [])
            if source_field in record
        }
        key_json = json.dumps(
            {"dimensions": key_values, "additional": additional_key_values},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        source_fields = {
            key: value for key, value in mapping.items()
            if isinstance(value, str)
        }
        return {
            "area_name": area_name,
            "area_type": cls._optional_text(
                cls._get_source_value(record, mapping, "area_type"), "area_type"
            ),
            "state": cls._optional_text(
                cls._get_source_value(record, mapping, "state"), "state"
            ),
            "area_code": key_values["area_code"],
            "parent_area_code": cls._optional_text(
                cls._get_source_value(record, mapping, "parent_area_code"), "parent_area_code"
            ),
            "reporting_year": year,
            "category_name": category_name,
            "category_code": key_values["category_code"],
            "legal_framework": cls._optional_text(
                cls._get_source_value(record, mapping, "legal_framework"), "legal_framework"
            ),
            "category_description": cls._optional_text(
                cls._get_source_value(record, mapping, "category_description"), "category_description"
            ),
            "registered_cases": cases,
            "official_crime_rate": rate,
            "population_denominator": population,
            "geographic_level": cls._optional_text(
                cls._get_source_value(record, mapping, "geographic_level"), "geographic_level"
            ) or key_values["area_type"],
            "source_fields": source_fields,
            "source_record": record,
            "source_record_key": hashlib.sha256(key_json.encode("utf-8")).hexdigest(),
        }

    @staticmethod
    def _find_or_create_area(db: Session, source: CrimeDataSource, normalized: Dict[str, Any]) -> CrimeGeographicArea:
        filters = {
            "source_id": source.id,
            "area_name": normalized["area_name"],
            "area_type": normalized["area_type"],
            "state": normalized["state"],
            "official_code": normalized["area_code"],
        }
        area = db.query(CrimeGeographicArea).filter_by(**filters).first()
        if area:
            return area

        parent = None
        if normalized["parent_area_code"]:
            parent = (
                db.query(CrimeGeographicArea)
                .filter_by(source_id=source.id, official_code=normalized["parent_area_code"])
                .first()
            )
        area = CrimeGeographicArea(**filters, parent_id=parent.id if parent else None)
        db.add(area)
        db.flush()
        return area

    @staticmethod
    def _find_or_create_category(db: Session, source: CrimeDataSource, normalized: Dict[str, Any]) -> Optional[CrimeCategory]:
        name = normalized["category_name"]
        if not name:
            return None
        category = (
            db.query(CrimeCategory)
            .filter_by(
                source_id=source.id,
                category_name=name,
                official_code=normalized["category_code"],
            )
            .first()
        )
        if category:
            category.applicable_legal_framework = normalized["legal_framework"]
            category.description = normalized["category_description"]
            return category
        category = CrimeCategory(
            source_id=source.id,
            category_name=name,
            official_code=normalized["category_code"],
            applicable_legal_framework=normalized["legal_framework"],
            description=normalized["category_description"],
        )
        db.add(category)
        db.flush()
        return category

    def synchronize(self, db: Session) -> CrimeImportBatch:
        if not self.is_configured():
            raise NCRBNotConfiguredError(
                "NCRB integration is inactive. Configure DATA_GOV_API_KEY, NCRB_RESOURCE_ID, "
                "NCRB_FIELD_MAPPING, and NCRB_API_ENABLED before synchronizing."
            )
        mapping = self.field_mapping()
        resource_id = settings.NCRB_RESOURCE_ID.strip()
        batch = CrimeImportBatch(resource_id=resource_id, status="running")
        db.add(batch)
        db.commit()
        db.refresh(batch)

        try:
            raw_records, metadata = self.fetch_all_records()
            now = datetime.now(timezone.utc)
            source_url = f"https://data.gov.in/resource/{quote(resource_id, safe='')}"
            source = db.query(CrimeDataSource).filter_by(resource_id=resource_id).first()
            if source is None:
                source = CrimeDataSource(
                    organization=ORGANIZATION,
                    dataset_title=settings.NCRB_DATASET_TITLE,
                    publication_year=settings.NCRB_DATA_YEAR,
                    source_url=source_url,
                    resource_id=resource_id,
                )
                db.add(source)
                db.flush()
            else:
                source.dataset_title = settings.NCRB_DATASET_TITLE or source.dataset_title
                source.publication_year = settings.NCRB_DATA_YEAR or source.publication_year
                source.source_url = source_url
            source.retrieved_at = now
            source.dataset_metadata = metadata
            batch.source_id = source.id
            batch.records_processed = len(raw_records)

            rejected = []
            rejected_count = 0
            inserted = 0
            updated = 0
            normalized_records = []
            areas_by_record_key = {}
            for record_index, raw_record in enumerate(raw_records):
                try:
                    normalized = self.normalize_record(raw_record, mapping)
                except ValueError as exc:
                    rejected_count += 1
                    rejected.append({
                        "record_index": record_index,
                        "reason": str(exc),
                        "source_record": raw_record,
                    })
                    continue
                normalized_records.append(normalized)

            for normalized in normalized_records:
                area = self._find_or_create_area(db, source, normalized)
                areas_by_record_key[normalized["source_record_key"]] = area
            for normalized in normalized_records:
                if normalized["parent_area_code"]:
                    area = areas_by_record_key[normalized["source_record_key"]]
                    parent = db.query(CrimeGeographicArea).filter_by(
                        source_id=source.id,
                        official_code=normalized["parent_area_code"],
                    ).first()
                    if area and parent:
                        area.parent_id = parent.id

            for normalized in normalized_records:
                area = areas_by_record_key[normalized["source_record_key"]]
                category = self._find_or_create_category(db, source, normalized)
                statistic = (
                    db.query(CrimeStatistic)
                    .filter_by(
                        source_id=source.id,
                        source_record_key=normalized["source_record_key"],
                    )
                    .first()
                )
                values = {
                    "area_id": area.id,
                    "category_id": category.id if category else None,
                    "source_id": source.id,
                    "reporting_year": normalized["reporting_year"],
                    "registered_cases": normalized["registered_cases"],
                    "official_crime_rate": normalized["official_crime_rate"],
                    "population_denominator": normalized["population_denominator"],
                    "geographic_level": normalized["geographic_level"],
                    "source_fields": normalized["source_fields"],
                    "source_record": normalized["source_record"],
                    "source_record_key": normalized["source_record_key"],
                    "retrieved_at": now,
                }
                if statistic is None:
                    db.add(CrimeStatistic(**values))
                    inserted += 1
                else:
                    for field, value in values.items():
                        setattr(statistic, field, value)
                    updated += 1

            batch.records_inserted = inserted
            batch.records_updated = updated
            batch.records_rejected = rejected_count
            batch.error_details = rejected or None
            batch.status = "partial" if rejected_count else "succeeded"
            batch.completed_at = now
            source.last_successful_sync = now
            db.commit()
            db.refresh(batch)
            return batch
        except NCRBIntegrationError as exc:
            db.rollback()
            batch = db.query(CrimeImportBatch).filter_by(id=batch.id).first()
            if batch:
                batch.status = "failed"
                batch.completed_at = datetime.now(timezone.utc)
                batch.error_details = [{"reason": str(exc)}]
                db.commit()
            raise
        except SQLAlchemyError:
            db.rollback()
            batch = db.query(CrimeImportBatch).filter_by(id=batch.id).first()
            if batch:
                batch.status = "failed"
                batch.completed_at = datetime.now(timezone.utc)
                batch.error_details = [{"reason": "Database transaction failed during synchronization."}]
                db.commit()
            raise


ncrb_service = NCRBService()
