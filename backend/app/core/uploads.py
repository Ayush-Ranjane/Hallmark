import ntpath
from dataclasses import dataclass
from os import SEEK_END
from typing import BinaryIO

from PIL import Image
from starlette.datastructures import UploadFile

from app.core.config import Settings
from app.core.errors import ApiError


IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg", {".jpg", ".jpeg"}),
    "PNG": ("image/png", "png", {".png"}),
}
ALLOWED_SUFFIXES = {suffix for _, _, suffixes in IMAGE_FORMATS.values() for suffix in suffixes}


@dataclass(frozen=True)
class ValidatedImage:
    filename: str
    media_type: str
    extension: str
    size_bytes: int
    width: int
    height: int
    stream: BinaryIO


def _stream_size(stream: BinaryIO) -> int:
    try:
        return stream.seek(0, SEEK_END)
    finally:
        stream.seek(0)


def validate_batch_limits(uploads: list[UploadFile], settings: Settings) -> None:
    """Check request-wide limits before decoding individual uploads."""
    if not uploads:
        raise ApiError(422, "VALIDATION_ERROR", "At least one image is required.")
    if len(uploads) > settings.max_batch_images:
        raise ApiError(413, "TOO_MANY_IMAGES", "The batch contains too many images.")
    if sum(_stream_size(upload.file) for upload in uploads) > settings.max_batch_bytes:
        raise ApiError(413, "BATCH_TOO_LARGE", "The batch exceeds the combined upload limit.")


def validate_image(upload: UploadFile, settings: Settings) -> ValidatedImage:
    """Validate a multipart upload and leave its owned stream at byte zero."""
    filename = upload.filename
    if not filename or filename in {".", ".."} or ntpath.basename(filename) != filename:
        raise ApiError(400, "INVALID_FILENAME", "Supply a filename without a directory path.")
    if ntpath.isreserved(filename):
        raise ApiError(400, "INVALID_FILENAME", "The filename contains reserved characters or names.")

    suffix = ntpath.splitext(filename)[1].lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ApiError(415, "UNSUPPORTED_IMAGE_FORMAT", "Only JPEG and PNG images are supported.")

    stream = upload.file
    size = _stream_size(stream)
    if size > settings.max_image_bytes:
        raise ApiError(413, "IMAGE_TOO_LARGE", "The image exceeds the upload size limit.")

    try:
        with Image.open(stream) as image:
            if image.format not in IMAGE_FORMATS:
                raise ApiError(415, "UNSUPPORTED_IMAGE_FORMAT", "Only JPEG and PNG images are supported.")
            media_type, extension, suffixes = IMAGE_FORMATS[image.format]
            if suffix not in suffixes:
                raise ApiError(415, "IMAGE_FORMAT_MISMATCH", "The extension does not match the image format.")
            width, height = image.size
            if width * height > settings.max_image_pixels:
                raise ApiError(413, "IMAGE_TOO_MANY_PIXELS", "The image exceeds the decoded pixel limit.")
            image.verify()

        stream.seek(0)
        with Image.open(stream) as image:
            image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ApiError(413, "IMAGE_TOO_MANY_PIXELS", "The image exceeds the decoded pixel limit.") from None
    except (OSError, ValueError, SyntaxError, EOFError):
        raise ApiError(400, "INVALID_IMAGE", "Image could not be decoded.") from None
    finally:
        stream.seek(0)

    return ValidatedImage(filename, media_type, extension, size, width, height, stream)
