from datetime import timezone
from pathlib import Path
import sys
import unittest
import uuid
import warnings

from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError, SAWarning
from sqlalchemy.orm import Session, configure_mappers

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.models import Application, Job, Resume, User  # noqa: E402


class ModelMetadataTests(unittest.TestCase):
    """Schema metadata and SQLAlchemy mapper tests (no DB round-trip required)."""

    def test_all_core_tables_registered_on_base_metadata(self) -> None:
        expected_tables = {"users", "resumes", "jobs", "applications"}
        self.assertTrue(expected_tables.issubset(set(Base.metadata.tables.keys())))

    def test_mappers_configure_without_sqlalchemy_warnings(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error", SAWarning)
            configure_mappers()


class ModelPostgresIntegrationTests(unittest.TestCase):
    """Integration tests verifying UUIDs, timestamps, relationships, and constraints."""

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")

    def tearDown(self) -> None:
        if hasattr(self, "db"):
            self.db.close()
        if hasattr(self, "transaction") and self.transaction.is_active:
            self.transaction.rollback()
        if hasattr(self, "connection"):
            self.connection.close()

    def _create_user(self, email: str = "alice@example.com") -> User:
        user = User(
            email=email,
            hashed_password="$2b$12$examplehashedpassword",
            full_name="Alice Example",
        )
        self.db.add(user)
        self.db.flush()
        return user

    def _create_job(self, title: str = "Backend Engineer") -> Job:
        job = Job(
            title=title,
            company="Northstar Labs",
            location="Remote",
            description="Build FastAPI and PostgreSQL services.",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            employment_type="full_time",
            experience_level="mid",
        )
        self.db.add(job)
        self.db.flush()
        return job

    def _create_resume(self, user: User, filename: str = "resume.pdf") -> Resume:
        resume = Resume(
            user_id=user.id,
            original_filename=filename,
            file_path=f"data/uploads/{user.id}/{filename}",
            extracted_text="Python FastAPI PostgreSQL",
            file_size_bytes=1024,
            mime_type="application/pdf",
            processing_status="completed",
        )
        self.db.add(resume)
        self.db.flush()
        return resume

    def test_uuids_utc_timestamps_and_bidirectional_relationships(self) -> None:
        user = self._create_user("  Alice@Example.COM ")
        self.assertEqual(user.email, "alice@example.com")
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertIsNotNone(user.created_at.tzinfo)
        self.assertEqual(user.created_at.utcoffset(), timezone.utc.utcoffset(None))

        resume = self._create_resume(user)
        job = self._create_job()

        application = Application(
            user_id=user.id,
            job_id=job.id,
            resume_id=resume.id,
            status="applied",
            notes="Submitted via company portal.",
        )
        self.db.add(application)
        self.db.flush()
        self.db.refresh(user)
        self.db.refresh(resume)
        self.db.refresh(job)

        self.assertEqual(job.required_skills, ["Python", "FastAPI", "PostgreSQL"])
        self.assertIn(resume, user.resumes)
        self.assertIn(application, user.applications)
        self.assertIn(application, job.applications)
        self.assertIn(application, resume.applications)
        self.assertEqual(application.user.id, user.id)
        self.assertEqual(application.job.id, job.id)
        self.assertEqual(application.resume.id, resume.id)

    def test_unique_normalized_email_constraint(self) -> None:
        self._create_user("bob@example.com")
        duplicate = User(
            email="BOB@EXAMPLE.COM",
            hashed_password="$2b$12$otherhashedpassword",
        )
        self.db.add(duplicate)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

    def test_resume_file_size_non_negative_and_status_constraints(self) -> None:
        user = self._create_user("carol@example.com")

        bad_size = Resume(
            user_id=user.id,
            original_filename="bad.pdf",
            file_path="data/uploads/bad.pdf",
            file_size_bytes=-1,
        )
        self.db.add(bad_size)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

        user = self._create_user("carol2@example.com")
        bad_status = Resume(
            user_id=user.id,
            original_filename="bad_status.pdf",
            file_path="data/uploads/bad_status.pdf",
            file_size_bytes=100,
            processing_status="invalid_state",
        )
        self.db.add(bad_status)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

    def test_application_unique_user_job_and_valid_status(self) -> None:
        user = self._create_user("dave@example.com")
        job = self._create_job()

        app1 = Application(user_id=user.id, job_id=job.id, status="saved")
        self.db.add(app1)
        self.db.flush()

        app_dup = Application(user_id=user.id, job_id=job.id, status="applied")
        self.db.add(app_dup)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

        user2 = self._create_user("dave2@example.com")
        job2 = self._create_job("ML Engineer")
        app_bad_status = Application(user_id=user2.id, job_id=job2.id, status="bogus")
        self.db.add(app_bad_status)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

    def test_application_cannot_reference_another_users_resume(self) -> None:
        user_a = self._create_user("user_a@example.com")
        user_b = self._create_user("user_b@example.com")
        resume_b = self._create_resume(user_b, "user_b_resume.pdf")
        job = self._create_job()

        cross_user_app = Application(
            user_id=user_a.id,
            job_id=job.id,
            resume_id=resume_b.id,
            status="saved",
        )
        self.db.add(cross_user_app)
        with self.assertRaises(IntegrityError):
            self.db.flush()
        self.db.rollback()

    def test_safe_deletion_behavior(self) -> None:
        user = self._create_user("eve@example.com")
        resume = self._create_resume(user)
        job = self._create_job()
        application = Application(
            user_id=user.id,
            job_id=job.id,
            resume_id=resume.id,
            status="applied",
        )
        self.db.add(application)
        self.db.flush()
        app_id = application.id

        # Deleting a resume sets application.resume_id to NULL instead of orphaning/deleting application
        self.db.delete(resume)
        self.db.flush()
        self.db.expire_all()
        surviving_app = self.db.get(Application, app_id)
        self.assertIsNotNone(surviving_app)
        self.assertIsNone(surviving_app.resume_id)

        # Deleting the user cascades to remaining applications
        self.db.delete(user)
        self.db.flush()
        self.db.expire_all()
        self.assertIsNone(self.db.get(Application, app_id))


if __name__ == "__main__":
    unittest.main()
