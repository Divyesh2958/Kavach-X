import os
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.dependencies import get_current_admin
from backend.models import SupportMessage, User
from backend.routes.support import (
    create_support_message,
    get_my_support_message,
    list_my_support_messages,
    list_support_messages_for_admin,
    mark_support_message_under_review,
    respond_to_support_message,
)
from backend.schemas.support import (
    SupportMessageCreate,
    SupportResponseCreate,
    SupportReviewUpdate,
)


class TestSupportMessages(unittest.TestCase):
    def setUp(self):
        file_descriptor, self.db_path = tempfile.mkstemp(suffix=".db", prefix="kavach_support_test_")
        os.close(file_descriptor)
        self.database_url = f"sqlite:///{Path(self.db_path).as_posix()}"
        self.engine = create_engine(self.database_url)
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)
        self.db = self.session_factory()
        self.user = self.create_user("person@example.test", "user")
        self.other_user = self.create_user("other@example.test", "user")
        self.admin = self.create_user("admin@example.test", "admin")

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        Path(self.db_path).unlink()

    def create_user(self, email, role):
        user = User(
            full_name=email.split("@")[0],
            email=email,
            phone=f"+100000{self.db.query(User).count() + 1}",
            password_hash="test-hash",
            role=role,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def submit(self, user, message="I need help understanding what steps I can take."):
        return create_support_message(
            SupportMessageCreate(message=message),
            current_user=user,
            db=self.db,
        )

    def test_submit_assigns_authenticated_owner_and_generates_reference(self):
        result = self.submit(self.user)
        stored = self.db.query(SupportMessage).one()

        self.assertEqual(stored.user_id, self.user.id)
        self.assertNotEqual(stored.user_id, self.other_user.id)
        self.assertEqual(stored.status, "Pending")
        self.assertTrue(result.reference_number.startswith("KX-SUP-"))
        self.assertEqual(result.reference_number, stored.reference_number)

    def test_submission_rejects_untrusted_owner_field_and_short_message(self):
        with self.assertRaises(ValidationError):
            SupportMessageCreate(message="A sufficiently long message", user_id=self.other_user.id)
        with self.assertRaises(HTTPException) as short_message:
            self.submit(self.user, "          ")
        self.assertEqual(short_message.exception.status_code, 422)

    def test_users_only_list_and_read_their_own_messages(self):
        own = self.submit(self.user)
        other = self.submit(self.other_user, "This message belongs to another account.")

        own_page = list_my_support_messages(
            limit=50,
            offset=0,
            current_user=self.user,
            db=self.db,
        )
        self.assertEqual(own_page["total"], 1)
        self.assertEqual(own_page["messages"][0]["reference_number"], own.reference_number)
        with self.assertRaises(HTTPException) as not_owned:
            get_my_support_message(message_id=other.id, current_user=self.user, db=self.db)
        self.assertEqual(not_owned.exception.status_code, 404)

    def test_regular_user_cannot_pass_admin_guard(self):
        with self.assertRaises(HTTPException) as forbidden:
            get_current_admin(self.user)
        self.assertEqual(forbidden.exception.status_code, 403)

    def test_admin_can_filter_review_and_respond_and_user_can_read_saved_response(self):
        created = self.submit(self.user)
        message = self.db.query(SupportMessage).filter_by(reference_number=created.reference_number).one()

        admin_page = list_support_messages_for_admin(
            status_filter="Pending",
            limit=20,
            offset=0,
            db=self.db,
        )
        self.assertEqual(admin_page["total"], 1)
        self.assertEqual(admin_page["messages"][0]["user_email"], self.user.email)

        reviewed = mark_support_message_under_review(
            message_id=message.id,
            update_in=SupportReviewUpdate(status="Under Review"),
            db=self.db,
        )
        self.assertEqual(reviewed["status"], "Under Review")

        response = respond_to_support_message(
            message_id=message.id,
            response_in=SupportResponseCreate(admin_response="You can contact a trusted local support service."),
            admin=self.admin,
            db=self.db,
        )
        self.assertEqual(response["status"], "Answered")
        self.assertEqual(message.responded_by, self.admin.id)

        owner_id = self.user.id
        self.db.close()
        self.engine.dispose()
        self.engine = create_engine(self.database_url)
        self.session_factory = sessionmaker(bind=self.engine)
        self.db = self.session_factory()
        owner = self.db.get(User, owner_id)
        saved = list_my_support_messages(
            limit=50,
            offset=0,
            current_user=owner,
            db=self.db,
        )
        self.assertEqual(saved["messages"][0]["admin_response"], response["admin_response"])
        self.assertEqual(saved["messages"][0]["status"], "Answered")
        self.assertIsNotNone(saved["messages"][0]["responded_at"])

    def test_admin_response_must_not_be_empty(self):
        created = self.submit(self.user)
        message = self.db.query(SupportMessage).filter_by(reference_number=created.reference_number).one()
        with self.assertRaises(HTTPException) as empty_response:
            respond_to_support_message(
                message_id=message.id,
                response_in=SupportResponseCreate(admin_response=" "),
                admin=self.admin,
                db=self.db,
            )
        self.assertEqual(empty_response.exception.status_code, 422)

if __name__ == "__main__":
    unittest.main()
