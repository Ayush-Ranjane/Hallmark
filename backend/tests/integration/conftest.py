from dataclasses import dataclass
from pathlib import Path
from shutil import rmtree
from time import perf_counter
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import PROJECT_ROOT, Settings
from app.main import app
from app.repositories.model_versions import register_model_version


@dataclass(frozen=True)
class PostgresHarness:
    client: TestClient
    owner: Engine
    schema: str
    storage_root: Path
    startup_ms: float


@pytest.fixture(scope="module")
def postgres():
    settings = Settings()
    if settings.database_url is None or settings.migration_database_url is None:
        pytest.fail("Set DATABASE_URL and MIGRATION_DATABASE_URL before running PostgreSQL tests.")
    runtime_url = make_url(settings.database_url.get_secret_value())
    migration_url = make_url(settings.migration_database_url.get_secret_value())
    if (
        runtime_url.username != "steel_user"
        or migration_url.username != "steel_migrator"
        or (runtime_url.host, runtime_url.port, runtime_url.database)
        != (migration_url.host, migration_url.port, migration_url.database)
    ):
        pytest.fail("Use the Hallmark runtime and migrator roles on the same database.")

    schema = f"hallmark_test_{uuid4().hex}"
    temp_root = (PROJECT_ROOT / "tmp").resolve()
    storage_root = temp_root / schema
    options = {"options": f"-csearch_path={schema}"}
    test_runtime_url = runtime_url.update_query_dict(options)
    test_migration_url = migration_url.update_query_dict(options)
    admin = create_engine(migration_url, hide_parameters=True, connect_args={"connect_timeout": 5})
    owner = create_engine(test_migration_url, hide_parameters=True, connect_args={"connect_timeout": 5})
    created_schema = False
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        created_schema = True
        with pytest.MonkeyPatch.context() as environment:
            for name, value in {
                "APP_ENV": "test",
                "DATABASE_URL": test_runtime_url.render_as_string(hide_password=False),
                "MIGRATION_DATABASE_URL": test_migration_url.render_as_string(hide_password=False),
                "LOCAL_STORAGE_DIR": str(storage_root),
                "LOG_LEVEL": "WARNING",
                "INFERENCE_CONCURRENCY": "1",
                "INFERENCE_BATCH_SIZE": "4",
                "MAX_BATCH_IMAGES": "20",
            }.items():
                environment.setenv(name, value)
            with owner.connect() as connection:
                assert connection.exec_driver_sql("SELECT current_schema()").scalar_one() == schema
            config = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
            command.upgrade(config, "head")
            command.check(config)
            grants_file = PROJECT_ROOT / "backend" / "alembic" / "runtime_grants.sql"
            with owner.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                connection.exec_driver_sql(f'GRANT USAGE ON SCHEMA "{schema}" TO steel_user')
                connection.exec_driver_sql(grants_file.read_text(encoding="utf-8"))
            started = perf_counter()
            with TestClient(app) as client:
                startup_ms = (perf_counter() - started) * 1000
                assert app.state.predictor is not None, "Provision the trusted TorchScript model before running these tests."
                register_model_version(owner, app.state.predictor)
                with app.state.database_engine.connect() as connection:
                    assert connection.exec_driver_sql("SELECT current_schema()").scalar_one() == schema
                yield PostgresHarness(client, owner, schema, storage_root, startup_ms)
    finally:
        owner.dispose()
        try:
            if created_schema:
                with admin.begin() as connection:
                    connection.execute(DropSchema(schema, cascade=True))
        finally:
            admin.dispose()
            if storage_root.exists():
                assert storage_root.resolve().parent == temp_root
                rmtree(storage_root)
