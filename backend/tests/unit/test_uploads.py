from io import BytesIO

import pytest
from starlette.datastructures import Headers, UploadFile

from app.core.errors import ApiError
from app.core.uploads import validate_batch_limits, validate_image


def upload(filename: str, payload: bytes) -> UploadFile:
    return UploadFile(
        BytesIO(payload),
        filename=filename,
        size=1,
        headers=Headers({"content-type": "text/plain"}),
    )


@pytest.mark.parametrize(
    ("format_", "filename", "media_type", "extension"),
    [
        ("PNG", "sample.PNG", "image/png", "png"),
        ("JPEG", "steel sample.jpeg", "image/jpeg", "jpg"),
    ],
)
def test_valid_image_metadata(settings, image_bytes, format_, filename, media_type, extension):
    payload = image_bytes(format_)
    file = upload(filename, payload)
    with file.file:
        image = validate_image(file, settings)
        assert (image.filename, image.media_type, image.extension) == (filename, media_type, extension)
        assert (image.width, image.height, image.size_bytes) == (20, 20, len(payload))
        assert image.stream.read() == payload


@pytest.mark.parametrize("filename", ["../sample.png", "C:sample.png", "NUL.png", "sample.png:stream"])
def test_unsafe_filenames_are_rejected(settings, image_bytes, filename):
    file = upload(filename, image_bytes())
    with file.file, pytest.raises(ApiError) as rejected:
        validate_image(file, settings)
    assert (rejected.value.status_code, rejected.value.code) == (400, "INVALID_FILENAME")


@pytest.mark.parametrize(
    ("filename", "format_", "status", "code"),
    [
        ("sample.png", None, 400, "INVALID_IMAGE"),
        ("sample.png", "JPEG", 415, "IMAGE_FORMAT_MISMATCH"),
        ("sample.png", "GIF", 415, "UNSUPPORTED_IMAGE_FORMAT"),
        ("sample.gif", "PNG", 415, "UNSUPPORTED_IMAGE_FORMAT"),
    ],
)
def test_rejects_corrupt_or_unsupported_files(settings, image_bytes, filename, format_, status, code):
    file = upload(filename, image_bytes(format_) if format_ else b"not an image")
    with file.file, pytest.raises(ApiError) as rejected:
        validate_image(file, settings)
    assert (rejected.value.status_code, rejected.value.code) == (status, code)


def test_rejects_truncated_jpeg(settings, image_bytes):
    file = upload("sample.jpg", image_bytes("JPEG")[:-25])
    with file.file, pytest.raises(ApiError) as rejected:
        validate_image(file, settings)
    assert rejected.value.code == "INVALID_IMAGE"


@pytest.mark.parametrize(
    ("payload_kind", "code"),
    [("bytes", "IMAGE_TOO_LARGE"), ("pixels", "IMAGE_TOO_MANY_PIXELS")],
)
def test_rejects_over_limit_uploads(settings, image_bytes, payload_kind, code):
    payload = b"x" * (settings.max_image_bytes + 1) if payload_kind == "bytes" else image_bytes(size=(21, 20))
    file = upload("sample.png", payload)
    with file.file, pytest.raises(ApiError) as rejected:
        validate_image(file, settings)
    assert (rejected.value.status_code, rejected.value.code) == (413, code)


@pytest.mark.parametrize(
    ("count", "size", "status", "code"),
    [
        (0, 1, 422, "VALIDATION_ERROR"),
        (3, 1, 413, "TOO_MANY_IMAGES"),
        (2, 1025, 413, "BATCH_TOO_LARGE"),
    ],
)
def test_rejects_batch_limits(settings, count, size, status, code):
    files = [upload("sample.png", b"x" * size) for _ in range(count)]
    try:
        with pytest.raises(ApiError) as rejected:
            validate_batch_limits(files, settings)
        assert (rejected.value.status_code, rejected.value.code) == (status, code)
    finally:
        for file in files:
            file.file.close()


def test_accepts_exact_batch_byte_and_file_limits(settings):
    first = upload("duplicate.png", b"x" * 1024)
    second = upload("duplicate.png", b"x" * 1024)
    with first.file, second.file:
        validate_batch_limits([first, second], settings)
        assert first.file.tell() == second.file.tell() == 0
