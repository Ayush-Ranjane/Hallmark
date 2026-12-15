from io import BytesIO

import pytest
from PIL import Image

from app.core.config import Settings


def pytest_addoption(parser):
    parser.addoption("--run-postgres", action="store_true", help="run tests in a disposable PostgreSQL schema")
    parser.addoption("--run-benchmark", action="store_true", help="measure the CPU API in a disposable schema")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.get_closest_marker("benchmark"):
            if not config.getoption("--run-benchmark"):
                item.add_marker(pytest.mark.skip(reason="requires --run-benchmark"))
        elif item.get_closest_marker("postgres") and not config.getoption("--run-postgres"):
            item.add_marker(pytest.mark.skip(reason="requires --run-postgres"))


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=None,
        migration_database_url=None,
        cors_origins=["http://localhost:5173"],
        max_image_bytes=1024,
        max_image_pixels=400,
        max_batch_images=2,
        max_batch_bytes=2048,
    )


@pytest.fixture
def image_bytes():
    def encode(format_: str = "PNG", size: tuple[int, int] = (20, 20)) -> bytes:
        with BytesIO() as buffer, Image.new("RGB", size, (120, 130, 140)) as image:
            image.save(buffer, format=format_)
            return buffer.getvalue()

    return encode
