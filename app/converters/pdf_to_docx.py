"""PDF to Word (.docx) converter."""

from __future__ import annotations

from pathlib import Path
from pdf2docx import Converter
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.converters.base import ConversionError


def convert_pdf_to_docx(input_pdf: Path, output_docx: Path) -> tuple[Path, str | None]:
    """Convert a PDF file to DOCX. Returns (output_path, optional_warning)."""
    try:
        reader = PdfReader(str(input_pdf))
    except PdfReadError as exc:
        raise ConversionError("The uploaded PDF appears corrupted or unreadable.") from exc

    if reader.is_encrypted:
        raise ConversionError("This PDF is password-protected. Unlock it first before converting.")

    if len(reader.pages) == 0:
        raise ConversionError("The uploaded PDF has no pages.")

    has_text = any((page.extract_text() or "").strip() for page in reader.pages[:5])
    warning = (
        "This PDF appears to be scanned (no selectable text detected). "
        "Run OCR first for editable text, or expect image-like output."
        if not has_text
        else "Complex layouts and tables may need small manual fixes."
    )

    cv = Converter(str(input_pdf))
    try:
        cv.convert(str(output_docx))
    except Exception as exc:
        raise ConversionError(f"Could not convert PDF to Word: {exc}", status_code=422) from exc
    finally:
        cv.close()

    if not output_docx.exists() or output_docx.stat().st_size == 0:
        raise ConversionError("Conversion produced an empty Word document.", status_code=422)

    return output_docx, warning
