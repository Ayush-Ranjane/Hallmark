import json
import logging
from time import perf_counter

from starlette.datastructures import MutableHeaders
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import get_request_id, unexpected_error_response


logger = logging.getLogger(__name__)


class APIRequestContext:
    """Apply the browser origin allowlist and log request metadata."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        request_id = get_request_id(request)
        state = request.app.state
        started = perf_counter()
        status = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        async def dispatch(inner_scope: Scope, inner_receive: Receive, inner_send: Send) -> None:
            try:
                await self.app(inner_scope, inner_receive, inner_send)
            except Exception as exc:
                if status is not None:
                    raise
                response = unexpected_error_response(request, exc)
                await response(inner_scope, inner_receive, inner_send)

        cors = CORSMiddleware(
            dispatch,
            allow_origins=state.settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
            expose_headers=["X-Request-ID"],
        )
        try:
            await cors(scope, receive, send_with_id)
        finally:
            route = getattr(scope.get("route"), "path", None)
            predictor = state.predictor
            logger.info("%s", json.dumps({
                "request_id": request_id,
                "method": request.method,
                "route": route,
                "status": status,
                "model_version": predictor.config["model_version"] if predictor is not None else None,
                "elapsed_ms": round((perf_counter() - started) * 1000, 2),
            }))
