import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO, StringIO
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

import pytest
import torch
from sqlalchemy import func, inspect, select, update
from sqlalchemy.engine import Engine

from app.db.models import Base, Inspection, InspectionBatch, Report
from app.main import app
from app.ml.gradcam import load_eager_model
from app.storage.local import LocalStorage


pytestmark = pytest.mark.postgres
FIXTURES = Path(__file__).resolve().parents[1] / "postman" / "fixtures"


def test_migration_and_runtime_grants(postgres):
    with postgres.owner.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0001"
        assert set(inspect(connection).get_table_names(schema=postgres.schema)) == {
            "alembic_version", *Base.metadata.tables,
        }
    with app.state.database_engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT current_user").scalar_one() == "steel_user"
        assert not connection.exec_driver_sql(
            "SELECT has_schema_privilege(current_user, current_schema(), 'CREATE')"
        ).scalar_one()
        assert not connection.exec_driver_sql(
            "SELECT has_column_privilege('inspections', 'defect_score', 'UPDATE')"
        ).scalar_one()
        assert not connection.exec_driver_sql(
            "SELECT has_table_privilege('inspection_feedback', 'UPDATE')"
        ).scalar_one()
    assert postgres.client.get("/health").json()["status"] == "ready"


def test_saved_single_batch_and_exports(postgres):
    client = postgres.client
    png = (FIXTURES / "hallmark-qa-strip.png").read_bytes()
    corrupt = (FIXTURES / "corrupt.png").read_bytes()
    file = ("duplicate.png", png, "image/png")
    single = client.post("/predict", files={"file": file})
    assert single.status_code == 200
    single_id = UUID(single.json()["inspection_id"])
    partial = client.post("/predict/batch", files=[
        ("files", file), ("files", ("corrupt.png", corrupt, "image/png")), ("files", file),
    ])
    assert partial.status_code == 200
    batch = partial.json()
    assert (batch["status"], batch["success_count"], batch["failure_count"]) == ("partial_failure", 2, 1)
    assert [item["input_index"] for item in batch["results"]] == [0, 1, 2]
    assert batch["results"][1]["error"]["code"] == "INVALID_IMAGE"
    batch_ids = [UUID(batch["results"][index]["prediction"]["inspection_id"]) for index in (0, 2)]
    assert len(set(batch_ids)) == 2

    with postgres.owner.connect() as connection:
        rows = connection.execute(select(Inspection.__table__).where(Inspection.id.in_([single_id, *batch_ids]))).all()
        stored_batch = connection.execute(select(InspectionBatch.__table__).where(
            InspectionBatch.id == UUID(batch["batch_id"])
        )).one()
        assert stored_batch.success_count == 2 and stored_batch.failure_count == 1
        assert sorted(row.input_index for row in rows if row.batch_id) == [0, 2]
        for record in rows:
            assert (postgres.storage_root / record.storage_key).read_bytes() == png

    path = f"/inspections/{single_id}"
    assert client.get(path + "/image").content == png
    review = client.post(path + "/feedback", json={"status": "confirmed_non_defective"})
    assert review.status_code == 201
    detail = client.get(path).json()
    assert detail["current_review"]["review_id"] == review.json()["review_id"]
    assert detail["defect_probability"] == single.json()["defect_probability"]

    # Use a private date scope so this test can run in any order.
    start = datetime(2092, 1, 1, tzinfo=timezone.utc)
    with postgres.owner.begin() as connection:
        connection.execute(update(Inspection).where(Inspection.id.in_([single_id, *batch_ids])).values(created_at=start))
    scope = {"model_version": "1.0.0", "start": start.isoformat(), "end": (start + timedelta(seconds=1)).isoformat()}
    assert client.get("/dashboard/summary", params=scope).json()["total_inspections"] == 3
    assert client.get("/analytics/distribution", params=scope).json()["verified_count"] == 1
    for format_, content_type in (("csv", "text/csv"), ("pdf", "application/pdf")):
        response = client.post("/reports/generate", json={"format": format_, "filters": scope})
        assert response.status_code == 201
        generated = response.json()
        assert generated["row_count"] == 3
        download = client.get(generated["download_url"])
        assert download.status_code == 200 and content_type in download.headers["Content-Type"]
        with postgres.owner.connect() as connection:
            key = connection.execute(select(Report.storage_key).where(Report.id == UUID(generated["report_id"]))).scalar_one()
        assert download.content == (postgres.storage_root / key).read_bytes()
        if format_ == "csv":
            exported = list(csv.DictReader(StringIO(download.content.decode("utf-8-sig"), newline="")))
            assert {UUID(row["inspection_id"]) for row in exported} == {single_id, *batch_ids}
        else:
            assert download.content.startswith(b"%PDF-")

    explanation = client.post(path + "/explain")
    assert explanation.status_code == 200 and not explanation.json()["cached"]
    assert client.get(explanation.json()["image_url"]).content.startswith(b"\x89PNG")
    assert client.post(path + "/explain").json()["cached"]


def test_matches_eager_checkpoint_on_synthetic_image(postgres):
    predictor = app.state.predictor
    assert predictor.eager_artifact_sha256 is not None
    eager = load_eager_model(app.state.settings.artifact_dir, predictor.eager_artifact_sha256)
    source = (FIXTURES / "hallmark-qa-strip.png").read_bytes()
    tensor = predictor.preprocess(BytesIO(source)).unsqueeze(0)
    with torch.inference_mode():
        reference = eager(tensor)
        scripted = predictor.model(tensor)
    torch.testing.assert_close(reference, scripted, rtol=1e-5, atol=1e-6)
    score = reference.sigmoid().item()
    prediction = predictor.predict(BytesIO(source))
    assert prediction.defect_probability == pytest.approx(score, abs=1e-6)
    assert prediction.predicted_class == int(score >= predictor.threshold)
    assert prediction.threshold == 0.16132855415344238


def inspection_count(engine: Engine) -> int:
    with engine.connect() as connection:
        return connection.execute(select(func.count()).select_from(Inspection)).scalar_one()


def test_database_failure_removes_uncommitted_file(postgres):
    before_rows = inspection_count(postgres.owner)
    before_files = set(postgres.storage_root.rglob("*.png"))
    png = (FIXTURES / "hallmark-qa-strip.png").read_bytes()
    with postgres.owner.begin() as connection:
        connection.exec_driver_sql("REVOKE INSERT ON inspections FROM steel_user")
    try:
        response = postgres.client.post("/predict", files={"file": ("db-failure.png", png, "image/png")})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "INSPECTION_NOT_CONFIRMED"
    finally:
        with postgres.owner.begin() as connection:
            connection.exec_driver_sql("GRANT INSERT ON inspections TO steel_user")
    assert inspection_count(postgres.owner) == before_rows
    assert set(postgres.storage_root.rglob("*.png")) == before_files


def test_storage_failure_does_not_insert_inspection(postgres, monkeypatch):
    before_rows = inspection_count(postgres.owner)
    blocked = LocalStorage(postgres.storage_root / "blocked-storage")
    (blocked.root / "inspections").write_bytes(b"Blocks directory creation")
    monkeypatch.setattr(app.state.inspection_service, "storage", blocked)
    png = (FIXTURES / "hallmark-qa-strip.png").read_bytes()

    response = postgres.client.post("/predict", files={"file": ("storage-failure.png", png, "image/png")})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "STORAGE_UNAVAILABLE"
    assert inspection_count(postgres.owner) == before_rows


def test_capacity_rejects_overlapping_request_then_recovers(postgres, monkeypatch):
    client = postgres.client
    png = (FIXTURES / "hallmark-qa-strip.png").read_bytes()
    original_predict = app.state.predictor.predict
    active = Event()
    release = Event()

    def pause_inference(source):
        active.set()
        if not release.wait(timeout=15):
            raise RuntimeError("Timed out waiting for the concurrent request")
        return original_predict(source)

    def submit():
        return client.post("/predict", files={"file": ("capacity.png", png, "image/png")})

    with monkeypatch.context() as patch:
        patch.setattr(app.state.predictor, "predict", pause_inference)
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(submit)
            try:
                assert active.wait(timeout=10), "The first request did not reach inference"
                busy = client.post("/predict/batch", files=[("files", ("busy.png", png, "image/png"))])
                assert busy.status_code == 429
                assert busy.json()["error"]["code"] == "INFERENCE_BUSY"
                assert client.get("/health").status_code == 200
            finally:
                release.set()
            assert first.result(timeout=15).status_code == 200

    assert submit().status_code == 200
