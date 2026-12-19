"""OCR (scanned PDF or image to searchable PDF) using ocrmypdf + Tesseract."""

from __future__ import annotations

from pathlib import Path

from app.config import find_binary
from app.converters.base import ConversionError, run_subprocess
from app.converters.images_to_pdf import convert_images_to_pdf


def run_ocr(input_path: Path, output_pdf: Path, language: str = "eng") -> Path:
    """Run OCR on a scanned PDF or image to produce a searchable PDF."""
    if not find_binary("tesseract"):
        raise ConversionError(
            "Tesseract OCR is not installed on this machine. "
            "Install Tesseract or run via Docker to use OCR.",
            status_code=503,
        )

    lang = language.strip().lower() or "eng"
    if not all(c.isalnum() or c in "+_" for c in lang):
        raise ConversionError("Invalid OCR language code.")

    source_pdf = input_path
    if input_path.suffix.lower() != ".pdf":
        source_pdf = input_path.parent / "ocr_input.pdf"
        convert_images_to_pdf([input_path], source_pdf, work_dir=input_path.parent)

    cmd = [
        "ocrmypdf",
        "--skip-text",
        "-l",
        lang,
        str(source_pdf),
        str(output_pdf),
    ]
    run_subprocess(cmd)

    if not output_pdf.exists() or output_pdf.stat().st_size == 0:
        raise ConversionError("OCR did not produce an output PDF.", status_code=422)
    return output_pdf
