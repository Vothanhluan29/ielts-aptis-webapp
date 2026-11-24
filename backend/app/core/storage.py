"""Bounded filesystem uploads with atomic publication and content deduplication."""
import hashlib
import logging
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

import anyio
from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.media import (
    AUDIO_EXTENSIONS, AUDIO_LIMIT, IMAGE_EXTENSIONS, IMAGE_FOLDERS,
    IMAGE_LIMIT, LISTENING_LIMIT, identify_media, media_root,
)

logger = logging.getLogger(__name__)
ALLOWED_EXTENSIONS = AUDIO_EXTENSIONS | IMAGE_EXTENSIONS
_upload_limiter = None


class _BoundedWriter:
    def __init__(self, output, limit):
        self.output = output
        self.limit = limit
        self.size = 0
        self.digest = hashlib.sha256()

    def write(self, data):
        if self.size + len(data) > self.limit:
            raise HTTPException(413, "File size exceeds the upload limit")
        written = self.output.write(data)
        self.size += written
        self.digest.update(data[:written])
        return written


def _save_file(file: UploadFile, folder: str, min_size: int) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", folder):
        raise HTTPException(400, "Invalid upload folder")
    if not file.filename:
        raise HTTPException(400, "Filename is empty")
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Unsupported media extension")
    is_image = extension in IMAGE_EXTENSIONS
    if folder in IMAGE_FOLDERS and not is_image:
        raise HTTPException(415, "Only images are allowed for this upload")
    if folder not in IMAGE_FOLDERS and ("audio" in folder or "listening" in folder) and is_image:
        raise HTTPException(415, "Only audio is allowed for this upload")
    limit = IMAGE_LIMIT if is_image else (
        LISTENING_LIMIT if folder in {"aptis_listening", "ielts_listening_audio"} else AUDIO_LIMIT
    )
    temporary_path = None
    started = time.perf_counter()
    try:
        source = file.file
        source.seek(0, os.SEEK_END)
        size = source.tell()
        source.seek(0)
        if size > limit:
            raise HTTPException(413, f"File size exceeds limit (Max {limit // (1024 * 1024)}MB)")
        if size < max(1, min_size):
            raise HTTPException(400, "Audio/image file is empty or too short. Please record or select it again.")
        detected = identify_media(source.read(32), extension)
        source.seek(0)
        if detected is None or detected[1].startswith("image/") != is_image:
            raise HTTPException(415, "File contents do not match a supported media type")
        actual_extension = detected[0]
        if extension in {".jpg", ".jpeg"} and actual_extension == ".jpg":
            actual_extension = extension
        directory = media_root() / folder
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".upload-", suffix=".part", delete=False) as output:
            temporary_path = Path(output.name)
            writer = _BoundedWriter(output, limit)
            shutil.copyfileobj(source, writer, length=256 * 1024)
        filename = f"{writer.digest.hexdigest()}{actual_extension}"
        destination = directory / filename
        if not destination.is_file() or destination.stat().st_size != writer.size:
            try:
                os.replace(temporary_path, destination)
                temporary_path = None
            except PermissionError:
                # Another uploader may have published the same hash between
                # the existence check and rename (Windows locks replacement).
                if not destination.is_file() or destination.stat().st_size != writer.size:
                    raise
        return f"{settings.BASE_URL.rstrip('/')}/static/{folder}/{filename}"
    except HTTPException as exc:
        logger.warning("Upload rejected folder=%s status=%d reason=%s", folder, exc.status_code, exc.detail)
        raise
    except OSError as exc:
        logger.exception("Upload storage_failed folder=%s elapsed_ms=%.1f", folder, (time.perf_counter() - started) * 1000)
        raise HTTPException(500, "Failed to save media file") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Failed to remove incomplete upload folder=%s", folder)


async def upload_file(file: UploadFile, folder_name: str, *, min_size: int = 0) -> str:
    global _upload_limiter
    if _upload_limiter is None:
        _upload_limiter = anyio.CapacityLimiter(settings.MEDIA_UPLOAD_CONCURRENCY)
    # Wait for the worker before FastAPI closes its spooled input on cancellation.
    return await anyio.to_thread.run_sync(_save_file, file, folder_name, min_size, limiter=_upload_limiter)
