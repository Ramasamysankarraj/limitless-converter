"""PDF pages to JPG/PNG images (returned as a ZIP archive)."""

from __future__ import annotations

import zipfile
from pathlib import Path
from pdf2image import convert_from_path
from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError, PDFSyntaxError

from app.converters.base import ConversionError


def convert_pdf_to_images(
    input_pdf: Path,
    output_zip: Path,
    img_format: str = "png",
    dpi: int = 150,
    work_dir: Path | None = None,
) -> Path:
    """Render each page of a PDF to JPG or PNG and package into a ZIP file."""
    fmt = img_format.lower()
    if fmt not in {"png", "jpg", "jpeg"}:
        raise ConversionError("Image format must be PNG or JPG.")
    if dpi < 72 or dpi > 300:
        raise ConversionError("DPI must be between 72 and 300.")

    pil_fmt = "JPEG" if fmt in {"jpg", "jpeg"} else "PNG"
    ext = "jpg" if pil_fmt == "JPEG" else "png"
    target_dir = work_dir or output_zip.parent

    try:
        images = convert_from_path(str(input_pdf), dpi=dpi)
    except PDFInfoNotInstalledError as exc:
        raise ConversionError(
            "Poppler (pdftoppm) is not installed on this machine. "
            "Install Poppler or run via Docker to convert PDF to images.",
            status_code=503,
        ) from exc
    except (PDFPageCountError, PDFSyntaxError) as exc:
        raise ConversionError("Could not read PDF pages. Ensure it is not corrupted or locked.") from exc

    if not images:
        raise ConversionError("No pages found in PDF.")

    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, img in enumerate(images, start=1):
            img_path = target_dir / f"page_{idx:03d}.{ext}"
            if pil_fmt == "JPEG":
                img.convert("RGB").save(img_path, format=pil_fmt, quality=90)
            else:
                img.save(img_path, format=pil_fmt)
            zf.write(img_path, arcname=img_path.name)

    return output_zip
