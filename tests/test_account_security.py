"""Isolated route tests; never use a real database or provider credentials."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.account import router as account_router
from app.api.auth import router as auth_router
from app.database.connection import get_db
from app.models.user import User
from app.security.monitoring import install_monitoring
from app.security.passwords import verify_password
from app.security.settings import SecuritySettings, get_security_settings


def test_profile_and_password_change() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        hide_parameters=True,
    )
    User.__table__.create(engine)
    app = FastAPI()
    install_monitoring(app)
    app.include_router(auth_router)
    app.include_router(account_router)
    config = SecuritySettings(
        JWT_SECRET="ci-only-test-secret-not-for-real-signing-12345",
        ALLOW_SIGNUP=True,
        _env_file=None,
    )

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[get_security_settings] = lambda: config
    base = "/api/v1/auth"
    email = "demo@example.com"
    original = "synthetic-old-password-long"
    replacement = "synthetic-replacement-password-long"
    change = {"current_password": original, "new_password": replacement}

    def login(client: TestClient, password: str, address: str = email) -> dict[str, str]:
        response = client.post(f"{base}/login", json={"email": address, "password": password})
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    try:
        with TestClient(app) as client:
            assert client.patch(f"{base}/me", json={"display_name": "Name"}).status_code == 401
            assert client.post(f"{base}/password", json=change).status_code == 401
            registration = client.post(f"{base}/register", json={"email": email, "password": original})
            assert registration.status_code == 201
            uid = UUID(registration.json()["id"])
            assert registration.json()["display_name"] is None
            other_email = "other@example.com"
            assert client.post(f"{base}/register", json={"email": other_email, "password": original}).status_code == 201
            headers = login(client, original)
            second_session = login(client, original)
            other_headers = login(client, original, other_email)

            profile = client.patch(f"{base}/me", headers=headers, json={"display_name": "  Demo User  "})
            assert profile.status_code == 200
            assert profile.json()["display_name"] == "Demo User"
            assert profile.json()["email"] == email
            assert "password_hash" not in profile.json()
            assert "password_change_attempts" not in profile.json()
            assert client.get(f"{base}/me", headers=other_headers).json()["display_name"] is None
            for forbidden in ("role", "email", "id", "token_version", "password_hash"):
                result = client.patch(f"{base}/me", headers=headers, json={"display_name": "Demo User", forbidden: "forbidden"})
                assert result.status_code == 422
            assert client.patch(f"{base}/me", headers=headers, json={"display_name": None}).json()["display_name"] is None
            assert client.patch(f"{base}/me", headers=headers, json={"display_name": "a" * 101}).status_code == 422

            bad_payload = {"current_password": original, "new_password": "too-short"}
            invalid = client.post(f"{base}/password", headers=headers, json=bad_payload)
            assert invalid.status_code == 422
            assert original not in invalid.text
            assert "too-short" not in invalid.text
            for _ in range(5):
                denied = client.post(f"{base}/password", headers=headers, json={**change, "current_password": "wrong-password"})
                assert denied.status_code == 400
            limited = client.post(f"{base}/password", headers=headers, json=change)
            assert limited.status_code == 429
            assert limited.headers["retry-after"] == "900"
            assert client.get(f"{base}/me", headers=headers).status_code == 200
            with Session(engine) as db:
                row = db.get(User, uid)
                assert row is not None and row.password_change_attempts == 5
                db.execute(update(User).where(User.id == uid).values(password_change_window_started_at=datetime.now(UTC) - timedelta(minutes=16)))
                db.commit()
            same = client.post(f"{base}/password", headers=headers, json={"current_password": original, "new_password": original})
            assert same.status_code == 400
            changed = client.post(f"{base}/password", headers=headers, json=change)
            assert changed.status_code == 204
            assert changed.content == b""
            for revoked in (headers, second_session):
                assert client.get(f"{base}/me", headers=revoked).status_code == 401
            assert client.get(f"{base}/me", headers=other_headers).status_code == 200
            assert client.post(f"{base}/login", json={"email": email, "password": original}).status_code == 401
            fresh = login(client, replacement)
            assert client.get(f"{base}/me", headers=fresh).status_code == 200
            with Session(engine) as db:
                row = db.get(User, uid)
                assert row is not None
                assert row.password_hash != replacement
                assert verify_password(replacement, row.password_hash)
                assert row.token_version == 1
                assert row.password_change_attempts == 2
    finally:
        engine.dispose()
