"""Images (JPG, PNG, HEIC, WEBP) to PDF converter."""

from __future__ import annotations

from pathlib import Path
import img2pdf
from PIL import Image, UnidentifiedImageError

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

from app.converters.base import ConversionError


def _normalize_image(src: Path, dest_dir: Path, index: int) -> Path:
    """Convert HEIC/WEBP/RGBA PNGs into clean RGB JPEG/PNG bytes compatible with img2pdf."""
    try:
        with Image.open(src) as img:
            ext = src.suffix.lower()
            has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
            if ext in {".heic", ".heif", ".webp"} or has_alpha or img.mode not in ("RGB", "L"):
                rgb = Image.new("RGB", img.size, (255, 255, 255))
                if has_alpha:
                    converted = img.convert("RGBA")
                    rgb.paste(converted, mask=converted.split()[-1])
                else:
                    rgb.paste(img.convert("RGB"))
                out_path = dest_dir / f"norm_{index}.jpg"
                rgb.save(out_path, format="JPEG", quality=95)
                return out_path
            return src
    except UnidentifiedImageError as exc:
        raise ConversionError(f"'{src.name}' is not a valid or supported image.") from exc


def convert_images_to_pdf(
    image_paths: list[Path],
    output_pdf: Path,
    page_size: str = "fit",
    work_dir: Path | None = None,
) -> Path:
    """Combine one or more images into a single PDF."""
    if not image_paths:
        raise ConversionError("Please upload at least one image.")

    norm_dir = work_dir or output_pdf.parent
    normalized = [_normalize_image(p, norm_dir, idx) for idx, p in enumerate(image_paths)]

    layout_fun = None
    if page_size.lower() == "a4":
        a4_pt = (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
        layout_fun = img2pdf.get_layout_fun(a4_pt)

    try:
        pdf_bytes = img2pdf.convert([str(p) for p in normalized], layout_fun=layout_fun)
        output_pdf.write_bytes(pdf_bytes)
    except Exception as exc:
        raise ConversionError(f"Failed to combine images into PDF: {exc}", status_code=422) from exc

    return output_pdf


def convert_heic_to_jpg(input_path: Path, output_jpg: Path) -> Path:
    """Convert a HEIC/HEIF image to JPG."""
    try:
        with Image.open(input_path) as img:
            img.convert("RGB").save(output_jpg, format="JPEG", quality=95)
    except UnidentifiedImageError as exc:
        raise ConversionError("Could not read HEIC image. Ensure pillow-heif is installed.") from exc
    return output_jpg
