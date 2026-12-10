from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import text

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.services.health_service import get_health_status  # noqa: E402


class DatabaseIntegrationTests(unittest.TestCase):
    """Tests for SQLAlchemy database plumbing and health check integration."""

    def test_normalize_database_url(self) -> None:
        self.assertEqual(
            db_session.normalize_database_url("postgresql://user:pass@localhost:5432/db"),
            "postgresql+psycopg://user:pass@localhost:5432/db",
        )
        self.assertEqual(
            db_session.normalize_database_url("postgres://user:pass@localhost:5432/db"),
            "postgresql+psycopg://user:pass@localhost:5432/db",
        )
        self.assertEqual(
            db_session.normalize_database_url("postgresql+psycopg://user:pass@localhost:5432/db"),
            "postgresql+psycopg://user:pass@localhost:5432/db",
        )

    def test_declarative_base_metadata_exists(self) -> None:
        self.assertIsNotNone(Base.metadata)

    def test_check_database_connection_not_configured(self) -> None:
        self.assertEqual(db_session.check_database_connection(""), "not_configured")

    def test_check_database_connection_unreachable_returns_disconnected(self) -> None:
        status = db_session.check_database_connection(
            "postgresql+psycopg://postgres:invalid@127.0.0.1:59999/nonexistent"
        )
        self.assertEqual(status, "disconnected")

    def test_health_status_without_database_url(self) -> None:
        settings = Settings(DATABASE_URL=None)
        health = get_health_status(settings)
        self.assertEqual(health.status, "ok")
        self.assertEqual(health.database, "not_configured")

    def test_get_db_raises_503_when_unconfigured(self) -> None:
        with patch.object(db_session, "SessionLocal", None):
            gen = db_session.get_db()
            with self.assertRaises(HTTPException) as ctx:
                next(gen)
            self.assertEqual(ctx.exception.status_code, 503)

    def test_live_postgresql_connection_when_configured(self) -> None:
        settings = get_settings()
        if not settings.DATABASE_URL:
            self.skipTest("DATABASE_URL is not configured in .env")

        self.assertEqual(db_session.check_database_connection(), "connected")

        health = get_health_status(settings)
        self.assertEqual(health.status, "ok")
        self.assertEqual(health.database, "connected")

        gen = db_session.get_db()
        db = next(gen)
        try:
            result = db.execute(text("SELECT 1")).scalar_one()
            self.assertEqual(result, 1)
        finally:
            gen.close()


if __name__ == "__main__":
    unittest.main()
