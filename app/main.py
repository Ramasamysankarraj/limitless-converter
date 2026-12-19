"""FastAPI application for Student File Converter."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from app.cleanup import cleanup_expired_jobs, create_job_dir, periodic_cleanup_loop, remove_job_dir
from app.config import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_BYTES,
    MAX_MEDIA_SIZE_BYTES,
    RATE_LIMIT_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
    get_capabilities,
    validate_magic_bytes,
)
from app.converters.base import ConversionError
from app.converters.compress import compress_pdf
from app.converters.images_to_pdf import convert_heic_to_jpg, convert_images_to_pdf
from app.converters.media import convert_video_to_mp3
from app.converters.ocr import run_ocr
from app.converters.office_to_pdf import convert_office_to_pdf
from app.converters.pdf_to_docx import convert_pdf_to_docx
from app.converters.pdf_to_excel import convert_pdf_to_excel
from app.converters.pdf_to_images import convert_pdf_to_images
from app.converters.pdf_to_pptx import convert_pdf_to_pptx
from app.converters.pdf_tools import merge_pdfs, protect_pdf, rotate_pdf, split_pdf, unlock_pdf

STATIC_DIR = Path(__file__).resolve().parent / "static"

_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cleanup_expired_jobs()
    task = asyncio.create_task(periodic_cleanup_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Limitless Converter", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(chrome-extension://.*|moz-extension://.*|http://(127\.0\.0\.1|localhost)(:\d+)?)$",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Original-Size", "X-Output-Size", "X-Converter-Note", "Content-Disposition"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

TOOL_RULES: dict[str, dict] = {
    "pdf-to-docx": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".docx", "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    "office-to-pdf": {"exts": ALLOWED_EXTENSIONS["office"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "images-to-pdf": {"exts": ALLOWED_EXTENSIONS["image"], "multi": True, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "heic-to-jpg": {"exts": {".heic", ".heif"}, "multi": False, "media": False, "out_ext": ".jpg", "mime": "image/jpeg"},
    "merge-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": True, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "split-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "rotate-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "compress-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "protect-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "unlock-pdf": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "pdf-to-images": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".zip", "mime": "application/zip"},
    "pdf-to-excel": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".xlsx", "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    "pdf-to-pptx": {"exts": ALLOWED_EXTENSIONS["pdf"], "multi": False, "media": False, "out_ext": ".pptx", "mime": "application/vnd.openxmlformats-officedocument.presentationml.presentation"},
    "ocr": {"exts": ALLOWED_EXTENSIONS["pdf"] | ALLOWED_EXTENSIONS["image"], "multi": False, "media": False, "out_ext": ".pdf", "mime": "application/pdf"},
    "mp4-to-mp3": {"exts": ALLOWED_EXTENSIONS["media"], "multi": False, "media": True, "out_ext": ".mp3", "mime": "audio/mpeg"},
}


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _rate_buckets[ip]
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a moment.")
    bucket.append(now)


async def _save_validated_uploads(
    files: list[UploadFile],
    job_dir: Path,
    allowed_exts: set[str],
    max_bytes: int,
    allow_multi: bool,
) -> tuple[list[Path], int]:
    if not files:
        raise ConversionError("Please upload at least one file.")
    if not allow_multi and len(files) > 1:
        raise ConversionError("This tool accepts one file at a time.")

    saved_paths: list[Path] = []
    total_input_bytes = 0

    for idx, upload in enumerate(files):
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in allowed_exts:
            expected = ", ".join(sorted(allowed_exts))
            raise ConversionError(f"Unsupported file type '{ext or 'unknown'}'. Expected: {expected}.")

        data = await upload.read()
        if not data:
            raise ConversionError("Uploaded file is empty.")
        if len(data) > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise ConversionError(f"File exceeds the {limit_mb} MB size limit.", status_code=413)

        if not validate_magic_bytes(ext, data[:64]):
            raise ConversionError(
                f"File contents do not match the '{ext}' format. Please check the file."
            )

        # Never use the user's original filename on disk
        safe_path = job_dir / f"input_{idx}{ext}"
        safe_path.write_bytes(data)
        saved_paths.append(safe_path)
        total_input_bytes += len(data)

    return saved_paths, total_input_bytes


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/api/capabilities")
async def capabilities() -> dict:
    return {
        "tools": get_capabilities(),
        "limits": {
            "max_file_mb": MAX_FILE_SIZE_BYTES // (1024 * 1024),
            "max_media_mb": MAX_MEDIA_SIZE_BYTES // (1024 * 1024),
        },
    }


@app.post("/api/convert/{tool}")
async def convert_file(
    tool: str,
    request: Request,
    files: Annotated[list[UploadFile], File(...)],
    pages: Annotated[str, Form()] = "",
    level: Annotated[str, Form()] = "balanced",
    page_size: Annotated[str, Form()] = "fit",
    angle: Annotated[int, Form()] = 90,
    password: Annotated[str, Form()] = "",
    img_format: Annotated[str, Form()] = "png",
    dpi: Annotated[int, Form()] = 150,
    language: Annotated[str, Form()] = "eng",
):
    _check_rate_limit(request)

    rule = TOOL_RULES.get(tool)
    if not rule:
        raise HTTPException(status_code=404, detail=f"Unknown conversion tool '{tool}'.")

    job_dir = create_job_dir()
    max_bytes = MAX_MEDIA_SIZE_BYTES if rule["media"] else MAX_FILE_SIZE_BYTES

    try:
        saved, total_in = await _save_validated_uploads(
            files=files,
            job_dir=job_dir,
            allowed_exts=rule["exts"],
            max_bytes=max_bytes,
            allow_multi=rule["multi"],
        )

        out_path = job_dir / f"converted{rule['out_ext']}"
        note: str | None = None

        if tool == "pdf-to-docx":
            out_path, note = await asyncio.to_thread(convert_pdf_to_docx, saved[0], out_path)
        elif tool == "office-to-pdf":
            out_path = await asyncio.to_thread(convert_office_to_pdf, saved[0], job_dir)
        elif tool == "images-to-pdf":
            out_path = await asyncio.to_thread(convert_images_to_pdf, saved, out_path, page_size, job_dir)
        elif tool == "heic-to-jpg":
            out_path = await asyncio.to_thread(convert_heic_to_jpg, saved[0], out_path)
        elif tool == "merge-pdf":
            out_path = await asyncio.to_thread(merge_pdfs, saved, out_path)
        elif tool == "split-pdf":
            out_path = await asyncio.to_thread(split_pdf, saved[0], out_path, pages)
        elif tool == "rotate-pdf":
            out_path = await asyncio.to_thread(rotate_pdf, saved[0], out_path, angle, pages)
        elif tool == "compress-pdf":
            out_path, note = await asyncio.to_thread(compress_pdf, saved[0], out_path, level)
        elif tool == "protect-pdf":
            out_path = await asyncio.to_thread(protect_pdf, saved[0], out_path, password)
        elif tool == "unlock-pdf":
            out_path = await asyncio.to_thread(unlock_pdf, saved[0], out_path, password)
        elif tool == "pdf-to-images":
            out_path = await asyncio.to_thread(convert_pdf_to_images, saved[0], out_path, img_format, dpi, job_dir)
        elif tool == "pdf-to-excel":
            out_path, note = await asyncio.to_thread(convert_pdf_to_excel, saved[0], out_path)
        elif tool == "pdf-to-pptx":
            out_path, note = await asyncio.to_thread(convert_pdf_to_pptx, saved[0], out_path, job_dir)
        elif tool == "ocr":
            out_path = await asyncio.to_thread(run_ocr, saved[0], out_path, language)
        elif tool == "mp4-to-mp3":
            out_path = await asyncio.to_thread(convert_video_to_mp3, saved[0], out_path)

        total_out = out_path.stat().st_size
        headers = {
            "X-Original-Size": str(total_in),
            "X-Output-Size": str(total_out),
            "Access-Control-Expose-Headers": "X-Original-Size, X-Output-Size, X-Converter-Note",
        }
        if note:
            headers["X-Converter-Note"] = note

        download_name = f"limitless_converter_{tool}{rule['out_ext']}"
        return FileResponse(
            path=str(out_path),
            media_type=rule["mime"],
            filename=download_name,
            headers=headers,
            background=BackgroundTask(remove_job_dir, job_dir),
        )
    except ConversionError as exc:
        remove_job_dir(job_dir)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        remove_job_dir(job_dir)
        raise HTTPException(status_code=500, detail=f"Unexpected conversion error: {exc}") from exc
