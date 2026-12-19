"""PDF manipulation tools: merge, split/extract, rotate, reorder/delete, protect/unlock."""

from __future__ import annotations

from pathlib import Path
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from app.converters.base import ConversionError


def _open_pdf(path: Path, password: str | None = None) -> PdfReader:
    """Open a PDF and validate that it is readable and unlocked."""
    try:
        reader = PdfReader(str(path))
    except PdfReadError as exc:
        raise ConversionError(f"'{path.name}' is corrupted or not a valid PDF.") from exc

    if reader.is_encrypted:
        if password is not None:
            if reader.decrypt(password) == 0:
                raise ConversionError("Incorrect password for this PDF.")
        else:
            raise ConversionError(f"'{path.name}' is password-protected. Unlock it first.")

    if len(reader.pages) == 0:
        raise ConversionError(f"'{path.name}' has no pages.")
    return reader


def parse_page_ranges(range_str: str, total_pages: int) -> list[int]:
    """Parse a 1-based range string like '1-3, 7, 10-12' into 0-based page indices."""
    if not range_str or not range_str.strip():
        raise ConversionError("Please enter a page range (for example: 1-3, 5).")

    indices: list[int] = []
    for part in range_str.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-")
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ConversionError(f"Invalid page range '{token}'. Use numbers like 1-3.")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start < 1 or end > total_pages or start > end:
                raise ConversionError(
                    f"Page range '{token}' is out of bounds (PDF has {total_pages} pages)."
                )
            indices.extend(range(start - 1, end))
        else:
            if not token.isdigit():
                raise ConversionError(f"Invalid page number '{token}'.")
            page_num = int(token)
            if page_num < 1 or page_num > total_pages:
                raise ConversionError(
                    f"Page {page_num} is out of bounds (PDF has {total_pages} pages)."
                )
            indices.append(page_num - 1)

    if not indices:
        raise ConversionError("No valid pages selected.")
    return indices


def merge_pdfs(input_pdfs: list[Path], output_pdf: Path) -> Path:
    """Merge two or more PDFs in the given order."""
    if len(input_pdfs) < 2:
        raise ConversionError("Please upload at least two PDF files to merge.")

    writer = PdfWriter()
    for pdf_path in input_pdfs:
        reader = _open_pdf(pdf_path)
        for page in reader.pages:
            writer.add_page(page)

    with output_pdf.open("wb") as f:
        writer.write(f)
    return output_pdf


def split_pdf(input_pdf: Path, output_pdf: Path, range_str: str) -> Path:
    """Extract selected pages (e.g. '1-3, 7') into a new PDF."""
    reader = _open_pdf(input_pdf)
    indices = parse_page_ranges(range_str, len(reader.pages))

    writer = PdfWriter()
    for idx in indices:
        writer.add_page(reader.pages[idx])

    with output_pdf.open("wb") as f:
        writer.write(f)
    return output_pdf


def rotate_pdf(input_pdf: Path, output_pdf: Path, angle: int = 90, range_str: str | None = None) -> Path:
    """Rotate all pages or selected pages by 90, 180, or 270 degrees clockwise."""
    if angle not in (90, 180, 270, -90):
        raise ConversionError("Rotation angle must be 90, 180, or 270 degrees.")

    reader = _open_pdf(input_pdf)
    target_indices = (
        set(parse_page_ranges(range_str, len(reader.pages)))
        if range_str and range_str.strip()
        else set(range(len(reader.pages)))
    )

    writer = PdfWriter()
    for idx, page in enumerate(reader.pages):
        if idx in target_indices:
            page.rotate(angle)
        writer.add_page(page)

    with output_pdf.open("wb") as f:
        writer.write(f)
    return output_pdf


def protect_pdf(input_pdf: Path, output_pdf: Path, password: str) -> Path:
    """Encrypt a PDF with a user password."""
    if not password:
        raise ConversionError("Please enter a password to protect the PDF.")
    reader = _open_pdf(input_pdf)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(password)

    with output_pdf.open("wb") as f:
        writer.write(f)
    return output_pdf


def unlock_pdf(input_pdf: Path, output_pdf: Path, password: str) -> Path:
    """Decrypt a password-protected PDF using the known password."""
    if not password:
        raise ConversionError("Please enter the PDF password.")
    reader = _open_pdf(input_pdf, password=password)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    with output_pdf.open("wb") as f:
        writer.write(f)
    return output_pdf
