"""PDF pages to JPG/PNG images (returned as a ZIP archive) using PyMuPDF."""

from __future__ import annotations

import zipfile
from pathlib import Path
import pymupdf
from PIL import Image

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
        doc = pymupdf.open(str(input_pdf))
    except Exception as exc:
        raise ConversionError("Could not read PDF. Ensure it is not corrupted or locked.") from exc

    try:
        if doc.needs_pass:
            raise ConversionError("This PDF is password-protected. Unlock it first.")
        if len(doc) == 0:
            raise ConversionError("No pages found in PDF.")

        with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for idx, page in enumerate(doc, start=1):
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                img_path = target_dir / f"page_{idx:03d}.{ext}"
                if pil_fmt == "JPEG":
                    img.save(img_path, format=pil_fmt, quality=90)
                else:
                    img.save(img_path, format=pil_fmt)
                zf.write(img_path, arcname=img_path.name)
    finally:
        doc.close()

    return output_zip
