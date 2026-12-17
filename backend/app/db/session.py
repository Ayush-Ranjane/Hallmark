from sqlalchemy import create_engine, select
from sqlalchemy.engine import Connection, Engine

from app.core.config import Settings
from app.db.models import Inspection


def create_runtime_engine(settings: Settings) -> Engine:
    if settings.database_url is None:
        raise ValueError("DATABASE_URL is required for runtime database access")

    pool_options = {"pool_size": 2, "max_overflow": 0, "pool_timeout": 5} if settings.app_env == "production" else {}
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
        **pool_options,
    )


def probe_database(connection: Connection) -> None:
    """Check connectivity and read access to the migrated inspection table."""
    connection.execute(select(Inspection.id).limit(0))
