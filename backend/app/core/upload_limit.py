from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import ApiError


MULTIPART_OVERHEAD_BYTES = 1024 * 1024


class PredictionUploadLimit:
    """Count raw multipart bytes before handing them to the form parser."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        root = scope.get("root_path", "").rstrip("/")
        path = scope.get("path", "").removeprefix(root)
        if scope["type"] != "http" or scope["method"] != "POST" or path not in {"/predict", "/predict/batch"}:
            await self.app(scope, receive, send)
            return

        settings = scope["app"].state.settings
        file_limit = settings.max_batch_bytes if path == "/predict/batch" else settings.max_image_bytes
        limit = file_limit + MULTIPART_OVERHEAD_BYTES
        content_length = Headers(scope=scope).get("content-length", "")
        try:
            declared_size = int(content_length)
        except ValueError:
            declared_size = 0
        received = 0

        async def receive_limited() -> Message:
            nonlocal received
            if declared_size > limit:
                raise ApiError(413, "PAYLOAD_TOO_LARGE", "The multipart request is too large.")
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise ApiError(413, "PAYLOAD_TOO_LARGE", "The multipart request is too large.")
            return message

        await self.app(scope, receive_limited, send)
