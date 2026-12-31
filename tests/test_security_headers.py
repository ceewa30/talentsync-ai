from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware.security import SecurityHeadersMiddleware

app = FastAPI()
app.add_middleware(SecurityHeadersMiddleware)


@app.get("/health")
def health():
    return {"status": "healthy"}


def test_security_headers():
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == (
        "strict-origin-when-cross-origin"
    )
    assert "camera=()" in response.headers["Permissions-Policy"]


def test_https_security_headers():
    client = TestClient(
        app,
        base_url="https://testserver",
    )
    response = client.get("/health")

    assert response.headers["Strict-Transport-Security"] == (
        "max-age=31536000"
    )


def test_http_does_not_include_hsts():
    client = TestClient(app)
    response = client.get("/health")

    assert "Strict-Transport-Security" not in response.headers