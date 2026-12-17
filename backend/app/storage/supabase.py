import logging
from io import BufferedReader, RawIOBase
from os import SEEK_END
from typing import BinaryIO
from urllib.parse import urlsplit

from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from botocore.response import StreamingBody
from botocore.session import Session

from app.core.config import Settings
from app.storage.base import StorageBackend, validate_key


CONTENT_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "csv": "text/csv",
}
PREFIXES = ("inspections/original_images/", "heatmaps/gradcam/", "reports/pdf/", "reports/csv/")


class ObjectBody(RawIOBase):
    """Expose a provider response as a managed, non-seekable binary stream."""

    def __init__(self, body: StreamingBody) -> None:
        super().__init__()
        self.body = body

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: bytearray) -> int:
        try:
            return self.body.readinto(buffer)
        except (BotoCoreError, OSError):
            raise OSError("Could not read the Supabase object body") from None

    def close(self) -> None:
        if not self.closed:
            try:
                self.body.close()
            finally:
                super().close()


class SupabaseStorage(StorageBackend):
    def __init__(self, settings: Settings) -> None:
        endpoint = settings.object_storage_endpoint
        access_key = settings.object_storage_access_key_id
        secret_key = settings.object_storage_secret_access_key
        if settings.storage_backend != "supabase" or endpoint is None or access_key is None or secret_key is None:
            raise ValueError("Supabase storage configuration is required")
        self.bucket = settings.object_storage_bucket
        endpoint = endpoint.rstrip("/")
        self.endpoint = urlsplit(endpoint)
        logging.getLogger("botocore").setLevel(logging.WARNING)
        self.client = Session().create_client(
            "s3",
            endpoint_url=endpoint,
            region_name=settings.object_storage_region,
            aws_access_key_id=access_key.get_secret_value(),
            aws_secret_access_key=secret_key.get_secret_value(),
            verify=True,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path", "payload_signing_enabled": True},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                connect_timeout=3,
                read_timeout=10,
                max_pool_connections=4,
                retries={"total_max_attempts": 1},
            ),
        )
        self.client.meta.events.register_first("before-sign.s3", self._verify_destination)

    def _verify_destination(self, request, **kwargs) -> None:
        target = urlsplit(request.url)
        bucket_path = f"{self.endpoint.path}/{self.bucket}"
        if (
            target.scheme != "https"
            or target.netloc != self.endpoint.netloc
            or not (target.path == bucket_path or target.path.startswith(bucket_path + "/"))
        ):
            raise OSError("Refusing to sign a request outside the configured Supabase bucket")

    def _operation(self, operation: str, **arguments):
        try:
            return getattr(self.client, operation)(Bucket=self.bucket, **arguments)
        except ClientError as error:
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if operation in {"head_object", "get_object"} and status == 404:
                raise FileNotFoundError("Supabase object was not found") from None
            if operation == "put_object" and status in {409, 412}:
                raise FileExistsError("Supabase object already exists or was concurrently written") from None
            raise OSError(f"Supabase {operation} failed (HTTP {status})") from None
        except BotoCoreError:
            raise OSError(f"Supabase {operation} failed") from None

    @staticmethod
    def _validate_object(key: str) -> None:
        validate_key(key)
        if not key.startswith(PREFIXES):
            raise ValueError("Storage key is outside the application prefixes")

    def save(self, key: str, source: BinaryIO) -> None:
        self._validate_object(key)
        content_type = CONTENT_TYPES.get(key.rsplit(".", 1)[-1])
        if content_type is None:
            raise ValueError("Unsupported storage content type")
        if self.exists(key):
            raise FileExistsError("Supabase object already exists")
        position = source.tell()
        try:
            size = source.seek(0, SEEK_END) - position
        finally:
            source.seek(position)
        self._operation(
            "put_object", Key=key, Body=source, ContentLength=size,
            ContentType=content_type, IfNoneMatch="*",
        )

    def read(self, key: str) -> BinaryIO:
        self._validate_object(key)
        response = self._operation("get_object", Key=key)
        return BufferedReader(ObjectBody(response["Body"]))

    def exists(self, key: str) -> bool:
        self._validate_object(key)
        try:
            self._operation("head_object", Key=key)
        except FileNotFoundError:
            return False
        return True

    def delete(self, key: str) -> None:
        self._validate_object(key)
        self._operation("delete_object", Key=key)

    def probe(self) -> None:
        self._operation("list_objects_v2", Prefix="inspections/original_images/", MaxKeys=1)

    def close(self) -> None:
        self.client.close()
