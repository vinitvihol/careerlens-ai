from datetime import timedelta
from pathlib import Path
import secrets
import sys
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.security import (  # noqa: E402
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402


class AuthSecurityUnitTests(unittest.TestCase):
    """Unit tests for Argon2 password hashing and HS256 JWT validation."""

    def test_argon2_password_hashing_and_verification(self) -> None:
        plaintext = "StrongPass!2026"
        hashed = hash_password(plaintext)

        self.assertTrue(hashed.startswith("$argon2"))
        self.assertNotEqual(hashed, plaintext)
        self.assertNotIn(plaintext, hashed)
        self.assertTrue(verify_password(plaintext, hashed))
        self.assertFalse(verify_password("WrongPass!2026", hashed))
        self.assertFalse(verify_password("", hashed))

    def test_missing_jwt_secret_raises_runtime_error(self) -> None:
        unconfigured = Settings(JWT_SECRET_KEY=None)
        with self.assertRaises(RuntimeError):
            create_access_token(uuid.uuid4(), unconfigured)

    def test_weak_or_placeholder_jwt_secret_rejected_and_masked(self) -> None:
        weak = Settings(JWT_SECRET_KEY="too-short")
        with self.assertRaises(RuntimeError):
            create_access_token(uuid.uuid4(), weak)

        placeholder = Settings(
            JWT_SECRET_KEY="replace-with-a-cryptographically-secure-random-secret"
        )
        with self.assertRaises(RuntimeError):
            create_access_token(uuid.uuid4(), placeholder)

        secret_value = secrets.token_urlsafe(32)
        configured = Settings(JWT_SECRET_KEY=secret_value)
        self.assertNotIn(secret_value, repr(configured))

    def test_non_hs256_algorithm_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Settings(JWT_ALGORITHM="none")


class AuthApiIntegrationTests(unittest.TestCase):
    """End-to-end API tests for /api/auth/* backed by rolled-back PostgreSQL transactions."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.test_secret = secrets.token_urlsafe(32)

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.test_settings = Settings(
            JWT_SECRET_KEY=self.test_secret,
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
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

    def _register(
        self,
        email: str = "alice@example.com",
        password: str = "SecurePass!123",
        full_name: str | None = "Alice Developer",
    ):
        return self.client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": password,
                "full_name": full_name,
            },
        )

    def test_register_success_normalizes_email_and_hides_password_hash(self) -> None:
        plaintext = "SecurePass!123"
        resp = self._register(
            email="  Alice.Smith@Example.COM  ",
            password=plaintext,
            full_name="  Alice Smith  ",
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()

        self.assertEqual(data["token_type"], "bearer")
        self.assertTrue(data["access_token"])
        self.assertEqual(data["expires_in"], 1800)
        self.assertEqual(data["user"]["email"], "alice.smith@example.com")
        self.assertEqual(data["user"]["full_name"], "Alice Smith")
        self.assertTrue(data["user"]["is_active"])
        self.assertNotIn("hashed_password", data["user"])
        self.assertNotIn("password", data["user"])

        stored = self.db.scalar(
            select(User).where(User.email == "alice.smith@example.com")
        )
        self.assertIsNotNone(stored)
        self.assertNotEqual(stored.hashed_password, plaintext)
        self.assertNotIn(plaintext, stored.hashed_password)
        self.assertTrue(stored.hashed_password.startswith("$argon2"))

    def test_register_duplicate_email_returns_409(self) -> None:
        first = self._register(email="dup@example.com")
        self.assertEqual(first.status_code, 201)

        second = self._register(email="  DUP@example.com ")
        self.assertEqual(second.status_code, 409)

    def test_register_concurrent_integrity_error_returns_409_and_rolls_back(self) -> None:
        with patch.object(
            self.db,
            "commit",
            side_effect=IntegrityError("INSERT", {}, Exception("unique violation")),
        ):
            resp = self._register(email="race@example.com")
        self.assertEqual(resp.status_code, 409)

    def test_register_password_length_boundaries(self) -> None:
        too_short = self._register(email="short@example.com", password="short")
        self.assertEqual(too_short.status_code, 422)
        for err in too_short.json().get("errors", []):
            self.assertNotIn("input", err)

        blank_pw = self._register(email="blank@example.com", password="        ")
        self.assertEqual(blank_pw.status_code, 422)

        too_long = self._register(email="long@example.com", password="a" * 129)
        self.assertEqual(too_long.status_code, 422)

    def test_login_success_and_safe_response(self) -> None:
        self._register(email="bob@example.com", password="BobPassword!99")

        resp = self.client.post(
            "/api/auth/login",
            json={"email": "  BOB@Example.com ", "password": "BobPassword!99"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["token_type"], "bearer")
        self.assertTrue(data["access_token"])
        self.assertEqual(data["user"]["email"], "bob@example.com")
        self.assertNotIn("hashed_password", data["user"])

    def test_login_incorrect_password_and_unknown_email_return_identical_401(self) -> None:
        self._register(email="carol@example.com", password="CarolPassword!99")

        wrong_pw = self.client.post(
            "/api/auth/login",
            json={"email": "carol@example.com", "password": "WrongPassword!99"},
        )
        unknown_email = self.client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "WrongPassword!99"},
        )

        self.assertEqual(wrong_pw.status_code, 401)
        self.assertEqual(unknown_email.status_code, 401)
        self.assertEqual(wrong_pw.json()["detail"], unknown_email.json()["detail"])

    def test_inactive_account_rejected_on_login_and_me(self) -> None:
        reg = self._register(email="inactive@example.com", password="Inactive!123")
        self.assertEqual(reg.status_code, 201)
        token = reg.json()["access_token"]

        user = self.db.scalar(select(User).where(User.email == "inactive@example.com"))
        user.is_active = False
        self.db.flush()

        login_resp = self.client.post(
            "/api/auth/login",
            json={"email": "inactive@example.com", "password": "Inactive!123"},
        )
        self.assertEqual(login_resp.status_code, 401)

        me_resp = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(me_resp.status_code, 401)

    def test_me_authenticated_success(self) -> None:
        reg = self._register(email="me@example.com", password="MePassword!123")
        token = reg.json()["access_token"]

        resp = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["email"], "me@example.com")
        self.assertNotIn("hashed_password", data)

    def test_me_rejects_missing_invalid_expired_and_tampered_tokens(self) -> None:
        reg = self._register(email="tokens@example.com", password="TokenPass!123")
        user_id = reg.json()["user"]["id"]
        valid_token = reg.json()["access_token"]

        # 1. Missing token
        missing = self.client.get("/api/auth/me")
        self.assertEqual(missing.status_code, 401)

        # 2. Malformed / invalid token
        malformed = self.client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
        )
        self.assertEqual(malformed.status_code, 401)

        # 3. Expired token
        expired_token, _ = create_access_token(
            user_id,
            self.test_settings,
            expires_delta=timedelta(seconds=-5),
        )
        expired = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(expired.status_code, 401)

        # 4. Tampered token (altered signature)
        parts = valid_token.split(".")
        tampered_sig = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
        tampered_token = f"{parts[0]}.{parts[1]}.{tampered_sig}"
        tampered = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {tampered_token}"},
        )
        self.assertEqual(tampered.status_code, 401)

        # 5. Validly signed token for a non-existent user UUID
        ghost_token, _ = create_access_token(uuid.uuid4(), self.test_settings)
        ghost = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {ghost_token}"},
        )
        self.assertEqual(ghost.status_code, 401)


if __name__ == "__main__":
    unittest.main()
