"""PDF compression using Ghostscript (with pure-Python pypdf fallback)."""

from __future__ import annotations

from pathlib import Path
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from app.config import find_binary
from app.converters.base import ConversionError, run_subprocess

GS_PRESETS = {
    "light": "/printer",
    "balanced": "/ebook",
    "strong": "/screen",
}


def compress_pdf(input_pdf: Path, output_pdf: Path, level: str = "balanced") -> tuple[Path, str | None]:
    """Compress a PDF using Ghostscript, or fall back to pypdf stream compression."""
    level = level.lower()
    if level not in GS_PRESETS:
        raise ConversionError("Compression level must be light, balanced, or strong.")

    try:
        reader = PdfReader(str(input_pdf))
    except PdfReadError as exc:
        raise ConversionError("The uploaded PDF is corrupted or unreadable.") from exc

    if reader.is_encrypted:
        raise ConversionError("This PDF is password-protected. Unlock it first.")

    gs_bin = find_binary("gs", "gswin64c", "gswin32c")
    if gs_bin:
        cmd = [
            gs_bin,
            "-sDEVICE=pdfwrite",
            "-dCompatibilityLevel=1.4",
            f"-dPDFSETTINGS={GS_PRESETS[level]}",
            "-dNOPAUSE",
            "-dQUIET",
            "-dBATCH",
            f"-sOutputFile={output_pdf}",
            str(input_pdf),
        ]
        run_subprocess(cmd)
        if not output_pdf.exists() or output_pdf.stat().st_size == 0:
            raise ConversionError("Ghostscript failed to produce a compressed PDF.", status_code=422)
        return output_pdf, None

    # Pure-Python fallback when Ghostscript is not installed locally
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    for page in writer.pages:
        page.compress_content_streams()
    writer.compress_identical_objects()

    with output_pdf.open("wb") as f:
        writer.write(f)

    return output_pdf, (
        "Ghostscript is not installed locally, so lossless stream compression was used. "
        "Install Ghostscript or run via Docker for stronger image downsampling."
    )
