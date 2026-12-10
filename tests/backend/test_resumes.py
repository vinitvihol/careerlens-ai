from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.resume_analyzer import analyze_resume_text  # noqa: E402


def _build_pdf_bytes(pages: list[str]) -> bytes:
    """Create a real in-memory PDF with the given page text strings."""
    doc = pymupdf.open()
    for page_text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), page_text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _build_blank_pdf_bytes() -> bytes:
    """Create a valid PDF page with no selectable text (simulates scanned/image-only)."""
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


class ResumeAnalyzerUnitTests(unittest.TestCase):
    """Unit tests for deterministic structured resume parsing."""

    def test_missing_fields_remain_null_or_empty(self) -> None:
        analysis = analyze_resume_text("Minimal note without contact or sections.")
        self.assertIsNone(analysis.full_name)
        self.assertIsNone(analysis.email)
        self.assertIsNone(analysis.phone)
        self.assertIsNone(analysis.professional_summary)
        self.assertEqual(analysis.education, [])
        self.assertEqual(analysis.work_experience, [])
        self.assertEqual(analysis.projects, [])
        self.assertEqual(analysis.certifications, [])
        self.assertEqual(analysis.technical_skills, [])
        self.assertEqual(analysis.soft_skills, [])
        self.assertEqual(analysis.languages, [])


class ResumeApiIntegrationTests(unittest.TestCase):
    """End-to-end API tests for /api/resumes/* with PostgreSQL & temp upload storage."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.test_secret = secrets.token_urlsafe(32)

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_dir = Path(self.temp_dir.name)
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.test_settings = Settings(
            JWT_SECRET_KEY=self.test_secret,
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
            RESUME_UPLOAD_DIR=str(self.upload_dir),
            MAX_RESUME_FILE_SIZE_BYTES=512 * 1024,  # 512 KB for fast oversized tests
        )

        def override_get_db():
            yield self.db

        def override_get_settings() -> Settings:
            return self.test_settings

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = override_get_settings
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        if hasattr(self, "db"):
            self.db.close()
        if hasattr(self, "transaction") and self.transaction.is_active:
            self.transaction.rollback()
        if hasattr(self, "connection"):
            self.connection.close()
        if hasattr(self, "temp_dir"):
            self.temp_dir.cleanup()

    def _register_and_get_headers(self, email: str) -> dict[str, str]:
        resp = self.client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "ResumePass!2026",
                "full_name": "Test User",
            },
        )
        self.assertEqual(resp.status_code, 201)
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_valid_pdf_upload_extraction_and_analysis(self) -> None:
        headers = self._register_and_get_headers("alice.resume@example.com")
        sample_text = "\n".join(
            [
                "Alice Johnson",
                "alice.johnson@example.com | +1 415-555-0192",
                "Professional Summary",
                "Backend engineer specializing in Python, FastAPI, and PostgreSQL.",
                "Work Experience",
                "- Senior Backend Engineer at Northstar Labs (2023-Present)",
                "Education",
                "- B.S. in Computer Science, State University",
                "Projects",
                "- CareerLens AI: Resume analysis platform",
                "Certifications",
                "- AWS Certified Developer",
                "Technical Skills",
                "Python, FastAPI, PostgreSQL, Docker, SQLAlchemy",
                "Soft Skills",
                "Communication, Leadership",
                "Languages",
                "English, Spanish",
            ]
        )
        pdf_bytes = _build_pdf_bytes([sample_text])

        resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("../../etc/alice_resume.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()

        self.assertEqual(data["processing_status"], "completed")
        self.assertEqual(data["page_count"], 1)
        self.assertEqual(data["original_filename"], "alice_resume.pdf")
        self.assertNotIn("file_path", data)
        self.assertIn("Northstar Labs", data["extracted_text"])

        analysis = data["structured_analysis"]
        self.assertEqual(analysis["full_name"], "Alice Johnson")
        self.assertEqual(analysis["email"], "alice.johnson@example.com")
        self.assertIn("415-555-0192", analysis["phone"])
        self.assertIn("Python", analysis["technical_skills"])
        self.assertIn("FastAPI", analysis["technical_skills"])
        self.assertIn("Communication", analysis["soft_skills"])
        self.assertIn("English", analysis["languages"])
        self.assertTrue(len(analysis["work_experience"]) >= 1)
        self.assertTrue(len(analysis["education"]) >= 1)
        self.assertTrue(len(analysis["projects"]) >= 1)
        self.assertTrue(len(analysis["certifications"]) >= 1)

        # Verify file was stored safely inside temp upload_dir
        stored_files = list(self.upload_dir.rglob("*.pdf"))
        self.assertEqual(len(stored_files), 1)
        self.assertTrue(stored_files[0].resolve().is_relative_to(self.upload_dir.resolve()))

    def test_multipage_pdf_extraction(self) -> None:
        headers = self._register_and_get_headers("multipage@example.com")
        pdf_bytes = _build_pdf_bytes(
            [
                "Jane Doe\njane@example.com\nSummary\nExperienced ML Engineer.",
                "Technical Skills\nPython, PyTorch, PostgreSQL\nEducation\nM.S. Computer Science",
            ]
        )
        resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("multipage.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["page_count"], 2)
        self.assertIn("Experienced ML Engineer", data["extracted_text"])
        self.assertIn("PyTorch", data["structured_analysis"]["technical_skills"])

    def test_scanned_or_blank_pdf_handled_gracefully(self) -> None:
        headers = self._register_and_get_headers("scanned@example.com")
        blank_pdf = _build_blank_pdf_bytes()
        resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["processing_status"], "failed")
        self.assertIn("OCR is not supported", data["error_message"])
        self.assertIsNone(data["extracted_text"])
        self.assertIsNone(data["structured_analysis"])

    def test_invalid_corrupted_empty_and_oversized_uploads_rejected(self) -> None:
        headers = self._register_and_get_headers("invalid@example.com")

        # 1. Empty file
        empty_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        self.assertEqual(empty_resp.status_code, 400)

        # 2. Non-PDF pretending to be a PDF
        fake_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("fake.pdf", b"not a pdf at all", "application/pdf")},
        )
        self.assertEqual(fake_resp.status_code, 400)

        # 3. Corrupted PDF header
        corrupt_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("corrupt.pdf", b"%PDF-1.4\n%%corrupted-bytes", "application/pdf")},
        )
        self.assertEqual(corrupt_resp.status_code, 400)

        # 4. Oversized file (> 512 KB test limit)
        oversized_payload = b"%PDF-1.4\n" + (b"0" * (512 * 1024 + 100))
        oversized_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("huge.pdf", oversized_payload, "application/pdf")},
        )
        self.assertEqual(oversized_resp.status_code, 413)

        # Confirm zero orphaned files left on disk
        self.assertEqual(list(self.upload_dir.rglob("*")), [])

    def test_missing_authentication_rejected(self) -> None:
        random_id = uuid.uuid4()
        pdf_bytes = _build_pdf_bytes(["Test Resume"])
        self.assertEqual(
            self.client.post(
                "/api/resumes/upload",
                files={"file": ("r.pdf", pdf_bytes, "application/pdf")},
            ).status_code,
            401,
        )
        self.assertEqual(self.client.get("/api/resumes").status_code, 401)
        self.assertEqual(self.client.get(f"/api/resumes/{random_id}").status_code, 401)
        self.assertEqual(
            self.client.get(f"/api/resumes/{random_id}/analysis").status_code, 401
        )
        self.assertEqual(self.client.delete(f"/api/resumes/{random_id}").status_code, 401)

    def test_listing_retrieval_analysis_cross_user_isolation_and_deletion(self) -> None:
        headers_a = self._register_and_get_headers("owner_a@example.com")
        headers_b = self._register_and_get_headers("owner_b@example.com")

        pdf_bytes = _build_pdf_bytes(["Owner A\nowner.a@example.com\nTechnical Skills\nPython"])
        upload_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers_a,
            files={"file": ("owner_a.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(upload_resp.status_code, 201)
        resume_id = upload_resp.json()["id"]

        # Owner A can list, get detail, and get analysis
        list_a = self.client.get("/api/resumes", headers=headers_a)
        self.assertEqual(list_a.status_code, 200)
        self.assertEqual(list_a.json()["total"], 1)
        self.assertNotIn("file_path", list_a.json()["items"][0])

        detail_a = self.client.get(f"/api/resumes/{resume_id}", headers=headers_a)
        self.assertEqual(detail_a.status_code, 200)

        analysis_a = self.client.get(f"/api/resumes/{resume_id}/analysis", headers=headers_a)
        self.assertEqual(analysis_a.status_code, 200)
        self.assertIn("Python", analysis_a.json()["analysis"]["technical_skills"])

        # User B cannot see, retrieve, analyze, or delete Owner A's resume
        list_b = self.client.get("/api/resumes", headers=headers_b)
        self.assertEqual(list_b.status_code, 200)
        self.assertEqual(list_b.json()["total"], 0)
        self.assertEqual(self.client.get(f"/api/resumes/{resume_id}", headers=headers_b).status_code, 404)
        self.assertEqual(
            self.client.get(f"/api/resumes/{resume_id}/analysis", headers=headers_b).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/api/resumes/{resume_id}", headers=headers_b).status_code,
            404,
        )

        # Owner A deletes resume -> DB row gone + stored file removed
        del_resp = self.client.delete(f"/api/resumes/{resume_id}", headers=headers_a)
        self.assertEqual(del_resp.status_code, 204)
        self.assertEqual(self.client.get(f"/api/resumes/{resume_id}", headers=headers_a).status_code, 404)
        self.assertEqual(list(self.upload_dir.rglob("*.pdf")), [])

    def test_database_failure_cleans_up_uploaded_file(self) -> None:
        headers = self._register_and_get_headers("dberr@example.com")
        pdf_bytes = _build_pdf_bytes(["DB Failure Test\nTechnical Skills\nPython"])

        with patch.object(
            self.db,
            "commit",
            side_effect=SQLAlchemyError("Simulated DB commit failure"),
        ):
            resp = self.client.post(
                "/api/resumes/upload",
                headers=headers,
                files={"file": ("fail.pdf", pdf_bytes, "application/pdf")},
            )

        self.assertEqual(resp.status_code, 500)
        # Ensure no orphaned PDF file remains on disk after rollback
        self.assertEqual(list(self.upload_dir.rglob("*.pdf")), [])


if __name__ == "__main__":
    unittest.main()
