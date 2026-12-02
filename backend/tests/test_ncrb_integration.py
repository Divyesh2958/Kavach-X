import json
import unittest
from unittest.mock import Mock, patch

import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import settings
from backend.database import Base
from backend.models import CrimeImportBatch, CrimeStatistic, User
from backend.routes.crime import get_crime_integration_status, get_crime_statistics
from backend.services.ncrb_service import (
    NCRBIntegrationError,
    NCRBNotConfiguredError,
    NCRBRateLimitError,
    NCRBService,
    NCRBTimeoutError,
)


TEST_MAPPING = {
    "area_name": "area_label",
    "area_type": "geo_level",
    "state": "state_label",
    "reporting_year": "year_value",
    "crime_category": "category_label",
    "registered_cases": "case_count",
    "official_crime_rate": "rate_value",
    "population_denominator": "population_value",
}

TEST_RECORD = {
    "area_label": "Mock City",
    "geo_level": "City",
    "state_label": "Mock State",
    "year_value": "2024",
    "category_label": "Mock category from mocked response",
    "case_count": "15",
    "rate_value": None,
    "population_value": None,
}


class TestNCRBIntegration(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.settings_patcher = patch.multiple(
            settings,
            DATA_GOV_API_KEY="test-api-key",
            NCRB_RESOURCE_ID="test-resource-id",
            NCRB_API_BASE_URL="https://api.data.gov.in/resource",
            NCRB_API_ENABLED=True,
            NCRB_DATA_YEAR=None,
            NCRB_DATASET_TITLE="Mock dataset for tests only",
            NCRB_FIELD_MAPPING=json.dumps(TEST_MAPPING),
        )
        self.settings_patcher.start()
        self.addCleanup(self.settings_patcher.stop)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @staticmethod
    def mock_response(records, total=None, status_code=200):
        payload = {"records": records}
        if total is not None:
            payload["total"] = total
        response = Mock(status_code=status_code)
        response.json.return_value = payload
        return response

    def test_missing_configuration_never_makes_external_request(self):
        missing_values = [
            {"NCRB_API_ENABLED": True, "DATA_GOV_API_KEY": ""},
            {"NCRB_API_ENABLED": True, "NCRB_RESOURCE_ID": ""},
            {"NCRB_API_ENABLED": False},
        ]
        for values in missing_values:
            with self.subTest(values=values), patch.multiple(settings, **values):
                service = NCRBService()
                service.http_get = Mock()
                with self.assertRaises(NCRBNotConfiguredError):
                    service.synchronize(self.db)
                service.http_get.assert_not_called()
        self.assertEqual(self.db.query(CrimeImportBatch).count(), 0)

    def test_successful_sync_preserves_source_fields_and_nulls(self):
        service = NCRBService(http_get=Mock(return_value=self.mock_response([TEST_RECORD], total=1)))
        batch = service.synchronize(self.db)

        statistic = self.db.query(CrimeStatistic).one()
        self.assertEqual(batch.status, "succeeded")
        self.assertEqual(batch.records_inserted, 1)
        self.assertEqual(statistic.registered_cases, 15)
        self.assertIsNone(statistic.official_crime_rate)
        self.assertIsNone(statistic.population_denominator)
        self.assertEqual(statistic.source_record, TEST_RECORD)
        self.assertEqual(statistic.source_fields["area_name"], "area_label")

        page = get_crime_statistics(
            area_id=None,
            year=2024,
            category_id=None,
            limit=100,
            offset=0,
            db=self.db,
        )
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["records"][0]["area_name"], "Mock City")
        self.assertEqual(page["records"][0]["registered_cases"], 15)
        self.assertEqual(page["records"][0]["organization"], "National Crime Records Bureau (NCRB)")

    def test_repeated_sync_updates_existing_statistic(self):
        service = NCRBService(http_get=Mock(return_value=self.mock_response([TEST_RECORD], total=1)))
        first = service.synchronize(self.db)
        second = service.synchronize(self.db)

        self.assertEqual(first.records_inserted, 1)
        self.assertEqual(second.records_updated, 1)
        self.assertEqual(self.db.query(CrimeStatistic).count(), 1)

    def test_invalid_negative_count_is_recorded_as_rejected(self):
        record = dict(TEST_RECORD, case_count="-1")
        service = NCRBService(http_get=Mock(return_value=self.mock_response([record], total=1)))
        batch = service.synchronize(self.db)

        self.assertEqual(batch.status, "partial")
        self.assertEqual(batch.records_rejected, 1)
        self.assertIn("cannot be negative", batch.error_details[0]["reason"])
        self.assertEqual(self.db.query(CrimeStatistic).count(), 0)

    def test_invalid_response_is_an_explicit_error_and_failed_import(self):
        response = Mock(status_code=200)
        response.json.return_value = {"items": []}
        service = NCRBService(http_get=Mock(return_value=response))

        with self.assertRaises(NCRBIntegrationError):
            service.synchronize(self.db)
        batch = self.db.query(CrimeImportBatch).one()
        self.assertEqual(batch.status, "failed")

    def test_timeout_and_rate_limit_are_explicit(self):
        service = NCRBService(http_get=Mock(side_effect=requests.Timeout()))
        with self.assertRaises(NCRBTimeoutError):
            service.fetch_page(limit=100, offset=0)

        service = NCRBService(http_get=Mock(return_value=self.mock_response([], status_code=429)))
        with self.assertRaises(NCRBRateLimitError):
            service.fetch_page(limit=100, offset=0)

    def test_http_error_is_explicit(self):
        service = NCRBService(http_get=Mock(return_value=self.mock_response([], status_code=503)))
        with self.assertRaisesRegex(NCRBIntegrationError, "HTTP 503"):
            service.fetch_page(limit=100, offset=0)

    def test_pagination_uses_offsets_and_aggregates_records(self):
        page_one = [dict(TEST_RECORD, area_label=f"City {index}") for index in range(100)]
        responses = [
            self.mock_response(page_one, total=101),
            self.mock_response([dict(TEST_RECORD, area_label="City 100")], total=101),
        ]
        service = NCRBService(http_get=Mock(side_effect=responses))
        records, _ = service.fetch_all_records()

        self.assertEqual(len(records), 101)
        calls = service.http_get.call_args_list
        self.assertEqual(calls[0].kwargs["params"]["offset"], 0)
        self.assertEqual(calls[1].kwargs["params"]["offset"], 100)

    def test_status_and_statistics_do_not_request_live_data(self):
        with patch.multiple(settings, NCRB_API_ENABLED=False, DATA_GOV_API_KEY=None, NCRB_RESOURCE_ID=None):
            status_response = get_crime_integration_status(self.db)
            self.assertEqual(status_response["message"], "Official NCRB crime statistics are not configured yet.")
            self.assertFalse(status_response["data_available"])

        page = get_crime_statistics(
            area_id=None,
            year=None,
            category_id=None,
            limit=100,
            offset=0,
            db=self.db,
        )
        self.assertEqual(page["total"], 0)
        self.assertEqual(page["records"], [])


if __name__ == "__main__":
    unittest.main()
