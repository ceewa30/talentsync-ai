from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.auth import router
from app.database.connection import get_db
from app.models.ai_usage import AIUsageDaily
from app.models.user import User
from app.security.monitoring import install_monitoring
from app.security.settings import SecuritySettings, get_security_settings


def test_auth_flow() -> None:
    """Exercise the real auth routes on an isolated database, never production data."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    User.__table__.create(engine)
    AIUsageDaily.__table__.create(engine)
    app = FastAPI()
    install_monitoring(app)
    app.include_router(router)
    config = SecuritySettings(
        JWT_SECRET="ci-only-test-secret-never-use-in-production-123",
        ALLOW_SIGNUP=True,
        _env_file=None,
    )

    def test_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[get_security_settings] = lambda: config
    base = "/api/v1/auth"
    payload = {"email": "demo@example.com", "password": "fictional-demo-password"}
    try:
        with TestClient(app) as client:
            assert client.get(f"{base}/me").status_code == 401
            invalid = client.post(f"{base}/register", json={**payload, "role": "admin"})
            assert invalid.status_code == 422
            assert payload["password"] not in invalid.text

            registration = client.post(f"{base}/register", json=payload)
            assert registration.status_code == 201
            assert registration.json()["role"] == "user"
            assert "password_hash" not in registration.json()
            assert client.post(f"{base}/register", json=payload).status_code == 409

            denied = client.post(
                f"{base}/login", json={**payload, "password": "incorrect-password"}
            )
            assert denied.status_code == 401
            token = client.post(f"{base}/login", json=payload)
            assert token.status_code == 200
            assert token.headers["cache-control"] == "no-store"
            headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
            profile = client.get(f"{base}/me", headers=headers)
            assert profile.status_code == 200
            assert profile.json()["email"] == payload["email"]
            assert client.get(f"{base}/admin/stats", headers=headers).status_code == 403
            assert (
                client.get(f"{base}/usage", headers=headers).json()["requests_used"]
                == 0
            )

            assert client.post(f"{base}/logout", headers=headers).status_code == 204
            assert client.get(f"{base}/me", headers=headers).status_code == 401

            config.ALLOW_SIGNUP = False
            assert client.post(f"{base}/register", json=payload).status_code == 403
    finally:
        engine.dispose()
