from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import uuid

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.rate_limit import reset_rate_limiter  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app, create_app  # noqa: E402
from app.models.user import User  # noqa: E402


def _make_multipage_pdf_bytes(num_pages: int) -> bytes:
    doc = pymupdf.open()
    for page_idx in range(num_pages):
        page = doc.new_page()
        page.insert_text(
            (72, 72),
            f"Candidate Page {page_idx + 1}\nPython FastAPI PostgreSQL",
            fontsize=11,
        )
    raw = doc.tobytes()
    doc.close()
    return raw


class SecurityHardeningUnitAndAppTests(unittest.TestCase):
    """Tests for security headers, CORS restrictions, and production docs gating."""

    def setUp(self) -> None:
        reset_rate_limiter()

    def tearDown(self) -> None:
        reset_rate_limiter()
        app.dependency_overrides.clear()

    def test_security_headers_and_private_cache_control(self) -> None:
        client = TestClient(app)

        health_resp = client.get("/api/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(health_resp.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(
            health_resp.headers.get("Referrer-Policy"),
            "strict-origin-when-cross-origin",
        )
        self.assertIn("camera=()", health_resp.headers.get("Permissions-Policy", ""))

        for private_path in ("/api/auth/me", "/api/resumes", f"/api/matches?resume_id={uuid.uuid4()}"):
            resp = client.get(private_path)
            self.assertEqual(resp.status_code, 401)
            self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
            self.assertEqual(resp.headers.get("Pragma"), "no-cache")
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")

    def test_production_disables_openapi_docs(self) -> None:
        prod_settings = Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=secrets.token_urlsafe(32),
        )
        prod_app = create_app(prod_settings)
        prod_client = TestClient(prod_app)

        self.assertEqual(prod_client.get("/docs").status_code, 404)
        self.assertEqual(prod_client.get("/redoc").status_code, 404)
        self.assertEqual(prod_client.get("/openapi.json").status_code, 404)
        self.assertNotIn("docs", prod_client.get("/").json())

        dev_client = TestClient(app)
        self.assertEqual(dev_client.get("/openapi.json").status_code, 200)

    def test_cors_restricts_methods_and_headers(self) -> None:
        client = TestClient(app)
        preflight = client.options(
            "/api/auth/login",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        self.assertEqual(preflight.status_code, 200)
        allowed_methods = preflight.headers.get("access-control-allow-methods", "")
        allowed_headers = preflight.headers.get("access-control-allow-headers", "")
        self.assertNotEqual(allowed_methods.strip(), "*")
        self.assertNotEqual(allowed_headers.strip(), "*")
        self.assertIn("POST", allowed_methods)
        self.assertIn("DELETE", allowed_methods)
        self.assertIn("Authorization", allowed_headers)
        self.assertNotIn("PUT", allowed_methods)


class SecurityHardeningPostgresTests(unittest.TestCase):
    """Integration tests requiring PostgreSQL for auth uniformity, PDF page caps, rate limits, and cleanup."""

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured.")
        reset_rate_limiter()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.test_settings = Settings(
            JWT_SECRET_KEY=secrets.token_urlsafe(32),
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
            RESUME_UPLOAD_DIR=self.temp_dir.name,
            MAX_RESUME_FILE_SIZE_BYTES=2 * 1024 * 1024,
            MAX_RESUME_PDF_PAGES=3,
            RATE_LIMIT_ENABLED=True,
            RATE_LIMIT_WINDOW_SECONDS=60,
            RATE_LIMIT_LOGIN_PER_MINUTE=2,
            RATE_LIMIT_REGISTER_PER_MINUTE=10,
            RATE_LIMIT_UPLOAD_PER_MINUTE=10,
            RATE_LIMIT_MATCHING_PER_MINUTE=10,
        )

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: self.test_settings
        self.client = TestClient(app)

    def tearDown(self) -> None:
        reset_rate_limiter()
        app.dependency_overrides.clear()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()
        self.temp_dir.cleanup()

    def test_inactive_account_login_matches_invalid_credentials_message(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "inactive.uniform@example.com",
                "password": "UniformPass!2026",
                "full_name": "Inactive Uniform",
            },
        )
        self.assertEqual(reg.status_code, 201)

        user = self.db.scalar(
            select(User).where(User.email == "inactive.uniform@example.com")
        )
        assert user is not None
        user.is_active = False
        self.db.flush()

        inactive_login = self.client.post(
            "/api/auth/login",
            json={
                "email": "inactive.uniform@example.com",
                "password": "UniformPass!2026",
            },
        )
        wrong_pw_login = self.client.post(
            "/api/auth/login",
            json={
                "email": "inactive.uniform@example.com",
                "password": "WrongPassword!99",
            },
        )
        self.assertEqual(inactive_login.status_code, 401)
        self.assertEqual(wrong_pw_login.status_code, 401)
        self.assertEqual(inactive_login.json()["detail"], wrong_pw_login.json()["detail"])
        self.assertEqual(inactive_login.json()["detail"], "Invalid email or password.")

    def test_pdf_exceeding_max_page_count_rejected_with_400(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "pages.cap@example.com",
                "password": "PageCapPass!2026",
                "full_name": "Page Cap",
            },
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        too_many_pages = _make_multipage_pdf_bytes(5)
        rejected = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("long_resume.pdf", too_many_pages, "application/pdf")},
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("3 pages", rejected.json()["detail"])

        allowed_pages = _make_multipage_pdf_bytes(3)
        accepted = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("ok_resume.pdf", allowed_pages, "application/pdf")},
        )
        self.assertEqual(accepted.status_code, 201)

    def test_rate_limiting_enforced_on_login_and_returns_retry_after(self) -> None:
        self.client.post(
            "/api/auth/register",
            json={
                "email": "ratelimit@example.com",
                "password": "RateLimitPass!2026",
                "full_name": "Rate Limit",
            },
        )

        # Two allowed login attempts (configured limit = 2)
        for idx in range(2):
            resp = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": f"10.0.0.{idx + 1}"},
                json={"email": "ratelimit@example.com", "password": "WrongPassword!99"},
            )
            self.assertEqual(resp.status_code, 401)

        # Third attempt exceeds limit even with a spoofed X-Forwarded-For header
        blocked = self.client.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": "203.0.113.99"},
            json={"email": "ratelimit@example.com", "password": "RateLimitPass!2026"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()["error_code"], "HTTP_429")
        self.assertGreaterEqual(int(blocked.headers.get("Retry-After", "0")), 1)
        self.assertEqual(blocked.headers.get("Cache-Control"), "no-store")

    def test_delete_resume_cleans_up_empty_user_directory(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "cleanup.dir@example.com",
                "password": "CleanupPass!2026",
                "full_name": "Cleanup Dir",
            },
        )
        user_id = reg.json()["user"]["id"]
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        up = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("single.pdf", _make_multipage_pdf_bytes(1), "application/pdf")},
        )
        self.assertEqual(up.status_code, 201)
        resume_id = up.json()["id"]

        user_dir = Path(self.temp_dir.name) / user_id
        self.assertTrue((user_dir / f"{resume_id}.pdf").is_file())

        deleted = self.client.delete(f"/api/resumes/{resume_id}", headers=headers)
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse((user_dir / f"{resume_id}.pdf").exists())
        self.assertFalse(user_dir.exists())


if __name__ == "__main__":
    unittest.main()
