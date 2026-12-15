from sqlalchemy import create_engine

from app.core.config import Settings
from app.ml.predictor import TorchScriptPredictor
from app.repositories.model_versions import register_model_version


def main() -> None:
    settings = Settings()
    if settings.migration_database_url is None:
        raise SystemExit("Set MIGRATION_DATABASE_URL to register the deployed model.")
    predictor = TorchScriptPredictor(settings.artifact_dir)
    engine = create_engine(
        settings.migration_database_url.get_secret_value(),
        connect_args={"connect_timeout": 5},
    )
    try:
        model_id = register_model_version(engine, predictor)
    finally:
        engine.dispose()
    print(f"Registered model {predictor.config['model_version']} ({model_id})")


if __name__ == "__main__":
    main()
