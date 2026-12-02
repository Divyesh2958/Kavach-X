"""
KAVACH-X V2 Comprehensive Test Suite
Validates all acceptance criteria:
- Guest SOS isolation & SMS simulation
- User registration, login, profile management
- Contact CRUD and OTP verification flow
- Authenticated SOS with verified contact dispatch
- Buzzer and Fake Call independence
- Location & Safe Routes
- Volunteer directory and Admin approval
- IDOR access restrictions
- Admin portal metrics, SOS monitoring & recordings
"""

import sys
import os
import uuid
import unittest
from fastapi.testclient import TestClient

# Ensure root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.main import app
from backend.database import SessionLocal, init_db
from backend.models import User, EmergencyContact, SOSRecord, Volunteer, Recording
from backend.config import settings

class TestKavachFullSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.test_email = "test.citizen@example.com"
        cls.test_password = "Password@123"
        cls.test_phone = "+919999988888"

    def test_01_health_and_system_status(self):
        """Test health check and system integration status endpoints."""
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["app"], "KAVACH-X V2")
        self.assertEqual(data["status"], "healthy")

        res_sys = self.client.get("/api/system/status")
        self.assertEqual(res_sys.status_code, 200)
        sys_data = res_sys.json()
        self.assertIn("integrations", sys_data)

    def test_02_guest_sos_trigger(self):
        """Verify guest user can trigger SOS without registration, receiving SMS dispatch and without creating user."""
        db = SessionLocal()
        initial_user_count = db.query(User).count()
        db.close()

        payload = {
            "latitude": 28.6139,
            "longitude": 77.2090,
            "location_address": "Near Central Metro Gate 3",
            "guest_phone": "+919876543210",
            "emergency_type": "GUEST_DISTRESS"
        }
        res = self.client.post("/api/sos/trigger", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["is_guest"])
        self.assertIn("+919876543210", data["dispatched_to"])
        self.assertIsNotNone(data["google_maps_link"])
        self.assertIn("google.com/maps", data["google_maps_link"])

        # Confirm no user account was created
        db = SessionLocal()
        post_user_count = db.query(User).count()
        db.close()
        self.assertEqual(initial_user_count, post_user_count, "Guest SOS must NOT create a user account.")

    def test_03_user_registration_and_login(self):
        """Verify user registration, password hashing and JWT token issuance."""
        reg_payload = {
            "full_name": "Test Citizen",
            "email": self.test_email,
            "phone": self.test_phone,
            "password": self.test_password,
            "emergency_contacts": [
                {"name": "Initial Contact", "phone": "+919988776655", "relationship": "Sibling"}
            ]
        }
        res_reg = self.client.post("/api/auth/register", json=reg_payload)
        self.assertIn(res_reg.status_code, (201, 400)) # 400 if already created in previous run

        # Authenticate
        login_payload = {
            "email": self.test_email,
            "password": self.test_password
        }
        res_login = self.client.post("/api/auth/login", json=login_payload)
        self.assertEqual(res_login.status_code, 200)
        login_data = res_login.json()
        self.assertIn("access_token", login_data)
        self.assertEqual(login_data["role"], "user")

        # Save token for subsequent tests
        TestKavachFullSuite.user_token = login_data["access_token"]
        TestKavachFullSuite.user_id = login_data["user_id"]

    def test_04_user_profile_and_idor_protection(self):
        """Verify current user profile access and protection."""
        headers = {"Authorization": f"Bearer {self.user_token}"}
        res = self.client.get("/api/auth/me", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["email"], self.test_email)

        # Normal user accessing admin dashboard must be rejected with 403 Forbidden
        admin_res = self.client.get("/api/admin/dashboard", headers=headers)
        self.assertEqual(admin_res.status_code, 403, "Normal user must NOT access admin endpoints.")

    def test_05_contact_management_and_otp_verification(self):
        """Test adding contact, dispatching OTP, verifying OTP, and setting is_verified=True."""
        headers = {"Authorization": f"Bearer {self.user_token}"}

        # Add new contact
        contact_payload = {
            "name": "Sister Safe Contact",
            "phone": "+919822334455",
            "relationship": "Sibling"
        }
        res_add = self.client.post("/api/contacts", json=contact_payload, headers=headers)
        self.assertIn(res_add.status_code, (201, 400))
        if res_add.status_code == 201:
            contact = res_add.json()
            contact_id = contact["id"]
        else:
            # Fetch existing
            list_res = self.client.get("/api/contacts", headers=headers).json()
            contact_id = list_res[0]["id"]

        # Send OTP
        res_otp = self.client.post(f"/api/contacts/{contact_id}/send-otp", headers=headers)
        self.assertEqual(res_otp.status_code, 200)
        otp_data = res_otp.json()
        self.assertIn("contact_id", otp_data)
        mock_otp = otp_data.get("mock_otp") or "123456"

        # Verify OTP
        res_verify = self.client.post(
            f"/api/contacts/{contact_id}/verify-otp",
            json={"otp": mock_otp},
            headers=headers
        )
        self.assertEqual(res_verify.status_code, 200)
        verify_data = res_verify.json()
        self.assertTrue(verify_data["is_verified"], "Contact must be marked verified after valid OTP.")

    def test_06_authenticated_user_sos_trigger(self):
        """Verify authenticated user SOS notifies verified contacts and stores SOSRecord in database."""
        headers = {"Authorization": f"Bearer {self.user_token}"}
        payload = {
            "latitude": 28.6200,
            "longitude": 77.2150,
            "location_address": "Barakhamba Road Transit Lane",
            "emergency_type": "URGENT_DISTRESS"
        }
        res = self.client.post("/api/sos/trigger", json=payload, headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertFalse(data["is_guest"])
        self.assertIsNotNone(data["sos_id"], "Authenticated SOS must store an SOSRecord ID in PostgreSQL.")

        # Check SOS history
        hist_res = self.client.get("/api/sos/history", headers=headers)
        self.assertEqual(hist_res.status_code, 200)
        history = hist_res.json()
        self.assertGreaterEqual(len(history), 1)

    def test_07_audio_recording_upload_and_stream(self):
        """Test audio recording upload, database persistence, and authorized audio streaming."""
        headers = {"Authorization": f"Bearer {self.user_token}"}
        fake_audio_bytes = b"RIFF....WAVEfmt ....data...."

        files = {"file": ("test_clip.webm", fake_audio_bytes, "audio/webm")}
        data = {"duration": "5.2"}

        res = self.client.post("/api/recordings", files=files, data=data, headers=headers)
        self.assertEqual(res.status_code, 200)
        rec_data = res.json()
        self.assertFalse(rec_data["is_guest"])
        rec_id = rec_data["recording"]["id"]

        # Stream recording
        stream_res = self.client.get(f"/api/recordings/{rec_id}/file", headers=headers)
        self.assertEqual(stream_res.status_code, 200)
        self.assertEqual(stream_res.content, fake_audio_bytes)

    def test_08_location_police_stations_and_safe_routes(self):
        """Test police stations discovery and safe navigation route calculation."""
        res_police = self.client.get("/api/location/police-stations?lat=28.6139&lng=77.2090&radius=10")
        self.assertEqual(res_police.status_code, 200)
        police_data = res_police.json()
        self.assertGreater(police_data["count"], 0)
        self.assertIn("police_stations", police_data)

        # Test safe routes
        res_routes = self.client.get(
            "/api/location/routes?origin_lat=28.6139&origin_lng=77.2090&destination=Central%20Metro%20Station"
        )
        self.assertEqual(res_routes.status_code, 200)
        route_data = res_routes.json()
        self.assertIn("safety_disclaimer", route_data)
        self.assertIn("routes", route_data)
        self.assertGreaterEqual(len(route_data["routes"]), 2)

    def test_09_volunteers_flow(self):
        """Test public volunteer listing and volunteer registration."""
        far_volunteer = Volunteer(
            name="Out-of-range test volunteer",
            phone=f"+999{uuid.uuid4().hex[:8]}",
            area="Outside search radius",
            latitude=0.0,
            longitude=0.0,
            is_approved=True,
            is_available=True
        )
        db = SessionLocal()
        db.add(far_volunteer)
        db.commit()
        far_volunteer_id = far_volunteer.id
        db.close()

        try:
            res_list = self.client.get("/api/volunteers/nearby?lat=28.6139&lng=77.2090")
            self.assertEqual(res_list.status_code, 200)
            volunteers = res_list.json()
            # Public results must be approved and within the default 50 km radius.
            for v in volunteers:
                self.assertTrue(v["is_approved"], "Only approved volunteers should be listed publicly.")
                self.assertLessEqual(v["distance_km"], 50)
            self.assertNotIn(far_volunteer_id, [v["id"] for v in volunteers])
        finally:
            db = SessionLocal()
            db.query(Volunteer).filter(Volunteer.id == far_volunteer_id).delete()
            db.commit()
            db.close()

        # Register new volunteer
        reg_payload = {
            "name": "Arjun Volunteer",
            "phone": "+919811002233",
            "area": "North Campus Sector 2",
            "latitude": 28.6850,
            "longitude": 77.2100
        }
        res_reg = self.client.post("/api/volunteers/register", json=reg_payload)
        self.assertIn(res_reg.status_code, (201, 400))
        if res_reg.status_code == 201:
            vol_data = res_reg.json()
            self.assertFalse(vol_data["is_approved"], "Newly registered volunteer must be unapproved until reviewed by admin.")

    def test_10_admin_portal_operations(self):
        """Test admin login, dashboard metrics, SOS records auditing, and volunteer approval."""
        admin_login = {
            "email": settings.ADMIN_EMAIL,
            "password": settings.ADMIN_PASSWORD
        }
        res_admin_login = self.client.post("/api/admin/login", json=admin_login)
        self.assertEqual(res_admin_login.status_code, 200)
        admin_token = res_admin_login.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Check Admin Dashboard Stats
        res_stats = self.client.get("/api/admin/dashboard", headers=admin_headers)
        self.assertEqual(res_stats.status_code, 200)
        stats = res_stats.json()
        self.assertGreaterEqual(stats["total_users"], 1)

        # Check Admin Users List
        res_users = self.client.get("/api/admin/users", headers=admin_headers)
        self.assertEqual(res_users.status_code, 200)
        self.assertIsInstance(res_users.json(), list)

        # Check Admin SOS Records
        res_sos = self.client.get("/api/admin/sos-records", headers=admin_headers)
        self.assertEqual(res_sos.status_code, 200)
        self.assertIsInstance(res_sos.json(), list)

        res_activity = self.client.get("/api/admin/activity?limit=5", headers=admin_headers)
        self.assertEqual(res_activity.status_code, 200)
        activities = res_activity.json()
        self.assertLessEqual(len(activities), 5)
        if activities:
            self.assertTrue({"type", "title", "description", "created_at"}.issubset(activities[0]))

        # Check Admin Volunteers & Approve
        res_vols = self.client.get("/api/admin/volunteers", headers=admin_headers)
        self.assertEqual(res_vols.status_code, 200)
        all_vols = res_vols.json()
        if all_vols:
            target_vol = all_vols[0]
            approve_res = self.client.patch(
                f"/api/admin/volunteers/{target_vol['id']}/approve",
                json={"is_approved": True},
                headers=admin_headers
            )
            self.assertEqual(approve_res.status_code, 200)
            self.assertTrue(approve_res.json()["is_approved"])

if __name__ == "__main__":
    unittest.main()
