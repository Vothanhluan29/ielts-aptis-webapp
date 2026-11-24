"""ASGI upload limits run before multipart parsing, with correlated request logs."""
import asyncio
from contextvars import ContextVar
import logging
from pathlib import Path
import re
import time
import uuid

from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException
from starlette.responses import FileResponse, JSONResponse
from starlette.staticfiles import StaticFiles

from app.core.config import settings
from app.core.media import AUDIO_EXTENSIONS, MULTIPART_OVERHEAD, UPLOAD_POLICIES, identify_media

request_id = ContextVar("media_request_id", default="-")
logger = logging.getLogger(__name__)


class _RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id.get()
        return True


def configure_media_logging():
    application_logger = logging.getLogger("app")
    application_logger.setLevel(settings.LOG_LEVEL.upper())
    if not application_logger.handlers:
        handler = logging.StreamHandler()
        handler.addFilter(_RequestIdFilter())
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"))
        application_logger.addHandler(handler)
    application_logger.propagate = False


class MediaRequestMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        supplied = next((value.decode("ascii", errors="ignore") for key, value in scope.get("headers", []) if key == b"x-request-id"), "")
        identifier = supplied if re.fullmatch(r"[A-Za-z0-9-]{1,64}", supplied) else uuid.uuid4().hex
        token = request_id.set(identifier)
        scope.setdefault("state", {})["request_id"] = identifier
        path = scope["path"]
        policy = UPLOAD_POLICIES.get((scope["method"], path.rstrip("/")))
        started = time.perf_counter()
        bytes_received = 0
        failure = None
        status = 500
        replacement_sent = False
        async def reject(code, detail):
            await JSONResponse({"detail": detail}, status_code=code, headers={"X-Request-ID": identifier})(scope, receive, send)

        async def limited_receive():
            nonlocal bytes_received, failure
            remaining = settings.UPLOAD_BODY_TIMEOUT_SECONDS - (time.perf_counter() - started)
            try:
                if remaining <= 0:
                    raise TimeoutError
                message = await asyncio.wait_for(receive(), min(settings.UPLOAD_IDLE_TIMEOUT_SECONDS, remaining))
            except TimeoutError:
                failure = (408, "Upload timed out while receiving file data")
                # Parser catches this type and closes any spooled files it owns.
                raise MultiPartException(failure[1]) from None
            if message["type"] == "http.disconnect":
                failure = (400, "Upload connection closed before the file completed")
                raise MultiPartException(failure[1])
            if message["type"] == "http.request":
                bytes_received += len(message.get("body", b""))
                if bytes_received > policy[1] + MULTIPART_OVERHEAD:
                    failure = (413, "Upload body exceeds the file size limit")
                    raise MultiPartException(failure[1])
            return message

        async def traced_send(message):
            nonlocal status, replacement_sent
            if failure:
                if not replacement_sent:
                    replacement_sent = True
                    status = failure[0]
                    await reject(*failure)
                return
            if message["type"] == "http.response.start":
                status = message["status"]
                message = {**message, "headers": [*message.get("headers", []), (b"x-request-id", identifier.encode())]}
            await send(message)

        try:
            if policy:
                length_headers = [value for key, value in scope.get("headers", []) if key == b"content-length"]
                if length_headers:
                    try:
                        lengths = {int(value) for value in length_headers}
                        if len(lengths) != 1 or min(lengths) < 0:
                            raise ValueError
                    except ValueError:
                        status = 400
                        return await reject(400, "Invalid Content-Length")
                    if next(iter(lengths)) > policy[1] + MULTIPART_OVERHEAD:
                        status = 413
                        return await reject(413, "Upload body exceeds the file size limit")
            await self.app(scope, limited_receive if policy else receive, traced_send)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            if policy or (path.startswith("/static/") and elapsed > 1000):
                logger.info("Media request_complete method=%s path=%s status=%d bytes_received=%d elapsed_ms=%.1f", scope["method"], path, status, bytes_received, elapsed)
            request_id.reset(token)


def _audio_mime(path):
    with open(path, "rb") as source:
        detected = identify_media(source.read(32), Path(path).suffix.lower())
    return detected[1] if detected and detected[1].startswith("audio/") else None


class MediaStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        # Never publish temporary uploads, even while a worker is still copying.
        if any(part.startswith(".upload-") for part in Path(path).parts):
            from starlette.exceptions import HTTPException
            raise HTTPException(404)
        response = await super().get_response(path, scope)
        # Conservatively cache student media in the browser only. UUID/hash file
        # URLs remain compatible, and Range/ETag processing stays in Starlette.
        public_folders = {
            "aptis_listening", "ielts_listening_audio", "ielts_listening_images",
            "aptis_speaking_images", "ielts_writing_images", "aptis_writing_images", "tips",
        }
        public = Path(path).parts and Path(path).parts[0] in public_folders
        response.headers["Cache-Control"] = "public, max-age=604800" if public else "private, max-age=3600"
        if isinstance(response, FileResponse) and Path(path).suffix.lower() in AUDIO_EXTENSIONS:
            mime = await run_in_threadpool(_audio_mime, response.path)
            if mime:
                response.headers["content-type"] = mime
        return response
