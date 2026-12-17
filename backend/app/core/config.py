import re
from pathlib import Path
from typing import Literal, Self

from pydantic import AnyHttpUrl, PositiveInt, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None
    artifact_dir: Path = Path("artifacts")
    storage_backend: Literal["local", "supabase"] = "local"
    local_storage_dir: Path = Path("storage")
    cors_origins: list[str] = ["http://localhost:5173"]
    max_image_bytes: PositiveInt = 10 * 1024 * 1024
    max_batch_images: PositiveInt = 20
    max_batch_bytes: PositiveInt = 50 * 1024 * 1024
    max_image_pixels: PositiveInt = 20_000_000
    inference_batch_size: PositiveInt = 4
    inference_concurrency: PositiveInt = 1
    max_report_rows: PositiveInt = 10_000
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    mlflow_tracking_uri: SecretStr | None = None
    object_storage_bucket: str | None = None
    object_storage_endpoint: str | None = None
    object_storage_region: str | None = None
    object_storage_access_key_id: SecretStr | None = None
    object_storage_secret_access_key: SecretStr | None = None

    @field_validator("artifact_dir", "local_storage_dir")
    @classmethod
    def resolve_project_path(cls, path: Path) -> Path:
        return (PROJECT_ROOT / path).resolve()

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        normalized = []
        for origin in origins:
            url = AnyHttpUrl(origin)
            if (
                url.username is not None
                or url.password is not None
                or url.query is not None
                or url.fragment is not None
                or url.path not in (None, "/")
            ):
                raise ValueError("CORS origins must contain only a scheme, host, and optional port")
            normalized.append(str(url).rstrip("/"))
        return normalized

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None

        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("Expected a valid SQLAlchemy URL") from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError("URL must use postgresql+psycopg and name a database")
        return value

    @model_validator(mode="after")
    def validate_cloud_storage(self) -> Self:
        if self.storage_backend == "local":
            return self
        if not re.fullmatch(
            r"https://[a-z0-9]{20}(?:\.storage)?\.supabase\.co/storage/v1/s3/?",
            self.object_storage_endpoint or "",
        ):
            raise ValueError("OBJECT_STORAGE_ENDPOINT must be the hosted Supabase HTTPS S3 endpoint")
        if self.object_storage_bucket != "hallmark-media":
            raise ValueError("OBJECT_STORAGE_BUCKET must be hallmark-media")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-\d+", self.object_storage_region or ""):
            raise ValueError("OBJECT_STORAGE_REGION must be the Supabase S3 signing region")
        for key in (self.object_storage_access_key_id, self.object_storage_secret_access_key):
            if key is None or not key.get_secret_value().strip():
                raise ValueError("Both OBJECT_STORAGE_ACCESS_KEY_ID and OBJECT_STORAGE_SECRET_ACCESS_KEY are required")
        return self

    @model_validator(mode="after")
    def require_production_database(self) -> Self:
        if self.app_env == "production" and self.database_url is None:
            raise ValueError("DATABASE_URL is required in production")
        return self
