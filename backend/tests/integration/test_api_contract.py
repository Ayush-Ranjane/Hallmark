import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.upload_limit import MULTIPART_OVERHEAD_BYTES
from app.main import app
from app.ml.predictor import Prediction
from app.services.inspection import InspectionService


FRONTEND_ORIGIN = "http://localhost:5173"


@pytest.fixture
def client(monkeypatch, settings):
    service = InspectionService(settings, Mock(), MagicMock(), Mock())
    # Exercise the ASGI stack with controlled dependencies and no database.
    for name, value in {
        "settings": settings,
        "predictor": None,
        "database_engine": None,
        "storage": None,
        "inspection_service": service,
    }.items():
        monkeypatch.setattr(app.state, name, value, raising=False)

    api = TestClient(app)
    try:
        yield api
    finally:
        api.close()


def assert_error(response, status, code):
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert UUID(error["request_id"])
    assert error["details"] is None


def test_unready_health_and_unavailable_model(client):
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "model_ready": False,
        "database_ready": False,
        "storage_ready": False,
        "model_version": None,
    }
    assert UUID(response.headers["X-Request-ID"])
    assert_error(client.get("/model/info"), 503, "MODEL_UNAVAILABLE")


def test_post_predict_saves_metadata_and_original_image(client, monkeypatch, image_bytes):
    service = app.state.inspection_service
    model_id = uuid4()
    created_at = datetime(2026, 12, 15, tzinfo=timezone.utc)
    threshold = 0.16132855415344238
    service.predictor.config = {"model_version": "1.0.0"}
    service.predictor.predict.return_value = Prediction(1, "Defective", threshold, threshold)
    persist = Mock(return_value=created_at)
    monkeypatch.setattr("app.services.inspection.model_version_id", Mock(return_value=model_id))
    monkeypatch.setattr("app.services.inspection.persist_inspection", persist)
    payload = image_bytes()
    saved = {}
    service.storage.save.side_effect = lambda key, stream: saved.update({key: stream.read()})

    response = client.post("/predict", files={"file": ("sample.png", payload, "image/png")})

    assert response.status_code == 200
    result = response.json()
    record = persist.call_args.args[1]
    assert UUID(result["inspection_id"]) == record.id
    assert record.model_id == model_id
    assert result["defect_probability"] == result["threshold"] == threshold
    assert result["created_at"] == "2026-12-15T00:00:00Z"
    assert saved == {f"inspections/original_images/{record.id}.png": payload}


def test_rejects_corrupt_file_with_allowed_origin(client):
    response = client.post(
        "/predict", files={"file": ("bad.png", b"invalid", "image/png")},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert_error(response, 400, "INVALID_IMAGE")
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND_ORIGIN
    assert "X-Request-ID" in response.headers["Access-Control-Expose-Headers"]


def test_rejects_missing_multipart_boundary(client):
    response = client.post("/predict", content=b"broken", headers={"Content-Type": "multipart/form-data"})
    assert_error(response, 400, "BAD_REQUEST")


def test_rejects_missing_file(client):
    assert_error(client.post("/predict"), 422, "VALIDATION_ERROR")


@pytest.mark.parametrize("declared_length", [False, True], ids=["chunked", "content-length"])
def test_raw_multipart_limits(client, settings, declared_length):
    limit = settings.max_image_bytes + MULTIPART_OVERHEAD_BYTES
    header = b'--qa\r\nContent-Disposition: form-data; name="file"; filename="sample.png"\r\n\r\n'
    parts = [header, b"x" * limit, b"\r\n--qa--\r\n"]
    body = b"".join(parts) if declared_length else iter(parts)
    response = client.post("/predict", content=body, headers={"Content-Type": "multipart/form-data; boundary=qa"})
    assert_error(response, 413, "PAYLOAD_TOO_LARGE")


def test_cors_preflight_origin_allowlist(client):
    headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type"}
    allowed = client.options("/predict", headers=headers | {"Origin": FRONTEND_ORIGIN})
    rejected = client.options("/predict", headers=headers | {"Origin": "https://unlisted.invalid"})
    assert allowed.status_code == 200
    assert allowed.headers["Access-Control-Allow-Origin"] == FRONTEND_ORIGIN
    assert rejected.status_code == 400
    assert "Access-Control-Allow-Origin" not in rejected.headers


def test_unexpected_error_preserves_request_id_and_hides_details(client, monkeypatch, image_bytes):
    service = app.state.inspection_service
    monkeypatch.setattr(service, "predict_one", Mock(side_effect=RuntimeError("private diagnostic details")))
    response = client.post(
        "/predict", files={"file": ("sample.png", image_bytes(), "image/png")},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert_error(response, 500, "INTERNAL_ERROR")
    assert "private diagnostic details" not in response.text
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND_ORIGIN


def test_request_log_uses_route_template_and_omits_query_data(client, caplog):
    with caplog.at_level("INFO", logger="app.core.http"):
        response = client.get("/inspections/invalid-id", params={"q": "private search"})
    assert_error(response, 422, "VALIDATION_ERROR")
    records = [record for record in caplog.records if record.name == "app.core.http"]
    log, = records
    data = json.loads(log.getMessage())
    assert data["route"] == "/inspections/{id}"
    assert data["status"] == 422
    assert data["request_id"] == response.headers["X-Request-ID"]
    assert "private search" not in log.getMessage()


def test_openapi_uses_expected_multipart_fields(client):
    spec = client.get("/openapi.json").json()
    for path, field in (("/predict", "file"), ("/predict/batch", "files")):
        body = spec["paths"][path]["post"]["requestBody"]["content"]["multipart/form-data"]
        name = body["schema"]["$ref"].split("/")[-1]
        assert field in spec["components"]["schemas"][name]["properties"]
