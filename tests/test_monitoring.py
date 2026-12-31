import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import generate_latest
from pydantic import BaseModel

from app.security.metrics import (
    REGISTRY,
    measure_ai_operation,
    record_quota_outcome,
)
from app.security.monitoring import install_monitoring


class ExampleBody(BaseModel):
    quantity: int


def test_request_monitoring_and_validation_redaction(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = FastAPI()
    install_monitoring(app)

    @app.get("/api/v1/examples/{record_id}")
    def example(record_id: str) -> dict[str, str]:
        return {"id": record_id}

    @app.post("/api/v1/examples")
    def validate_example(body: ExampleBody) -> dict[str, int]:
        return {"quantity": body.quantity}

    caplog.set_level("INFO", logger="talentsync.requests")
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/examples/private-record-abc?text=private-query-xyz"
        )
        assert response.status_code == 200
        assert response.headers["x-request-id"]
        assert response.headers["cache-control"] == "no-store"

        invalid = client.post(
            "/api/v1/examples", json={"quantity": "sensitive-input-abc"}
        )
        assert invalid.status_code == 422
        assert "sensitive-input-abc" not in invalid.text

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert 'route="/api/v1/examples/{record_id}"' in metrics.text
        assert "talentsync_http_request_duration_seconds_bucket" in metrics.text

    log_entries = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "talentsync.requests"
    ]
    assert any(
        entry["route"] == "/api/v1/examples/{record_id}" for entry in log_entries
    )
    assert "private-record-abc" not in caplog.text
    assert "private-query-xyz" not in caplog.text
    assert "private-record-abc" not in metrics.text
    assert "private-query-xyz" not in metrics.text


def test_ai_operation_and_quota_metrics() -> None:
    record_quota_outcome("granted")
    record_quota_outcome("denied")

    with measure_ai_operation("resume_parse"):
        pass

    with pytest.raises(ValueError), measure_ai_operation("job_parse"):
        raise ValueError("test input")

    metrics = generate_latest(REGISTRY).decode()
    assert 'talentsync_ai_quota_reservations_total{outcome="granted"}' in metrics
    assert 'talentsync_ai_quota_reservations_total{outcome="denied"}' in metrics
    assert 'operation="resume_parse",outcome="success"' in metrics
    assert 'operation="job_parse",outcome="error"' in metrics
    assert "test input" not in metrics


def test_ai_quota_metric():
    metric = "talentsync_ai_quota_reservations_total"
    labels = {"outcome": "granted"}

    before = REGISTRY.get_sample_value(metric, labels) or 0.0

    record_quota_outcome("granted")

    after = REGISTRY.get_sample_value(metric, labels)

    assert after == before + 1
