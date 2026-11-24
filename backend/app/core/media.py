"""Shared media paths, limits and inexpensive container identification."""
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app.core.config import settings

MIB = 1024 * 1024
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".webm", ".m4a", ".mp4", ".ogg", ".aac", ".flac"}
IMAGE_LIMIT = 10 * MIB
AUDIO_LIMIT = 50 * MIB
LISTENING_LIMIT = 200 * MIB
MULTIPART_OVERHEAD = 64 * 1024

UPLOAD_POLICIES = {
    ("POST", "/api/listening/upload"): ("ielts_listening_audio", LISTENING_LIMIT),
    ("POST", "/api/listening/upload-image"): ("ielts_listening_images", IMAGE_LIMIT),
    ("POST", "/api/speaking/upload"): ("ielts_speaking_audio", AUDIO_LIMIT),
    ("POST", "/api/writing/admin/upload-image"): ("ielts_writing_images", IMAGE_LIMIT),
    ("POST", "/api/aptis/listening/upload"): ("aptis_listening", LISTENING_LIMIT),
    ("POST", "/api/aptis/speaking/upload"): ("aptis_speaking_audio", AUDIO_LIMIT),
    ("POST", "/api/aptis/speaking/admin/upload-image"): ("aptis_speaking_images", IMAGE_LIMIT),
    ("POST", "/api/aptis/writing/admin/upload-image"): ("aptis_writing_images", IMAGE_LIMIT),
    ("PATCH", "/api/users/me/avatar"): ("avatars", IMAGE_LIMIT),
    ("POST", "/api/aptis/tips/admin/upload-image"): ("tips", IMAGE_LIMIT),
}
IMAGE_FOLDERS = {folder for folder, limit in UPLOAD_POLICIES.values() if limit == IMAGE_LIMIT}


def media_root() -> Path:
    root = Path(settings.MEDIA_ROOT).expanduser()
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root
    return root.resolve()


def identify_media(header: bytes, original_extension: str = "") -> tuple[str, str] | None:
    """Identify a container, not codec validity; no expensive decoding."""
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if header.startswith((b"GIF87a", b"GIF89a")):
        return ".gif", "image/gif"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return ".webp", "image/webp"
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ".wav", "audio/wav"
    if header.startswith(b"\x1aE\xdf\xa3"):
        return ".webm", "audio/webm"
    if header[4:8] == b"ftyp":
        return ".m4a", "audio/mp4"
    if header.startswith(b"OggS"):
        return ".ogg", "audio/ogg"
    if header.startswith(b"fLaC"):
        return ".flac", "audio/flac"
    if header.startswith(b"ID3"):
        return ".mp3", "audio/mpeg"
    if len(header) >= 2 and header[0] == 255 and header[1] & 224 == 224:
        if original_extension == ".aac" or header[1] & 6 == 0:
            return ".aac", "audio/aac"
        return ".mp3", "audio/mpeg"
    return None


def local_media_path(url: str) -> Path | None:
    """Resolve a static URL, including an old host, without leaving MEDIA_ROOT."""
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    if not path.startswith("/static/"):
        return None
    relative = Path(path.removeprefix("/static/"))
    root = media_root()
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or ".." in relative.parts:
        raise ValueError("Invalid media path")
    if parsed.scheme and parsed.scheme not in {"http", "https"}:
        raise ValueError("Invalid media URL scheme")
    return target
