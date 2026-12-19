"""Configuration, limits, file-type validation, and system tool discovery."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

TEMP_ROOT = Path(os.getenv("CONVERTER_TEMP_DIR", Path(tempfile.gettempdir()) / "student-converter"))
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_MEDIA_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB
CONVERSION_TIMEOUT_SECONDS = 60
CLEANUP_TTL_SECONDS = 600  # 10 minutes
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW_SECONDS = 60

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "pdf": {".pdf"},
    "office": {".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".odt", ".odp", ".ods"},
    "image": {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"},
    "text": {".txt", ".md"},
    "media": {".mp4", ".mov", ".mkv", ".webm", ".avi"},
}

ALL_ALLOWED_EXTENSIONS = set().union(*ALLOWED_EXTENSIONS.values())

# Magic byte prefixes for real file type verification
MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".pptx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".odt": (b"PK\x03\x04",),
    ".odp": (b"PK\x03\x04",),
    ".ods": (b"PK\x03\x04",),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".ppt": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}


def find_binary(*names: str) -> str | None:
    """Return the path to the first available executable in PATH."""
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def get_capabilities() -> dict[str, bool]:
    """Detect which external system tools are installed on the host."""
    return {
        "libreoffice": find_binary("soffice", "libreoffice") is not None,
        "ghostscript": find_binary("gs", "gswin64c", "gswin32c") is not None,
        "tesseract": find_binary("tesseract") is not None,
        "poppler": find_binary("pdftoppm") is not None,
        "ffmpeg": find_binary("ffmpeg") is not None,
    }


def validate_magic_bytes(ext: str, header: bytes) -> bool:
    """Verify that the file's leading bytes match its declared extension."""
    ext = ext.lower()
    if ext in {".txt", ".md"}:
        # Reject binary files disguised as text
        return b"\x00" not in header[:512]
    if ext in {".heic", ".heif"}:
        return b"ftyp" in header[:32]
    if ext == ".webp":
        return header.startswith(b"RIFF") and b"WEBP" in header[:16]
    if ext in {".mp4", ".mov"}:
        return b"ftyp" in header[:32] or b"moov" in header[:32]
    if ext in {".mkv", ".webm"}:
        return header.startswith(b"\x1a\x45\xdf\xa3")
    if ext == ".avi":
        return header.startswith(b"RIFF")
    sigs = MAGIC_SIGNATURES.get(ext)
    if not sigs:
        return True
    return any(header.startswith(sig) for sig in sigs)
