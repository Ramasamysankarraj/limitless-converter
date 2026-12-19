"""PDF to PowerPoint (.pptx) converter using pdf2image + python-pptx."""

from __future__ import annotations

from pathlib import Path
from pdf2image import convert_from_path
from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError, PDFSyntaxError
from pptx import Presentation
from pptx.util import Inches

from app.converters.base import ConversionError


def convert_pdf_to_pptx(input_pdf: Path, output_pptx: Path, work_dir: Path | None = None) -> tuple[Path, str]:
    """Render each PDF page as an image slide in a PowerPoint deck."""
    target_dir = work_dir or output_pptx.parent
    try:
        images = convert_from_path(str(input_pdf), dpi=150)
    except PDFInfoNotInstalledError as exc:
        raise ConversionError(
            "Poppler (pdftoppm) is not installed on this machine. "
            "Install Poppler or run via Docker to convert PDF to PowerPoint.",
            status_code=503,
        ) from exc
    except (PDFPageCountError, PDFSyntaxError) as exc:
        raise ConversionError("Could not read PDF pages. Ensure it is not corrupted or locked.") from exc

    if not images:
        raise ConversionError("No pages found in PDF.")

    prs = Presentation()
    blank_layout = prs.slide_layouts[6]

    for idx, img in enumerate(images, start=1):
        img_path = target_dir / f"slide_{idx:03d}.png"
        img.save(img_path, format="PNG")

        # Match slide aspect ratio to first page
        if idx == 1:
            width_in = 10.0
            height_in = width_in * (img.height / max(img.width, 1))
            prs.slide_width = Inches(width_in)
            prs.slide_height = Inches(height_in)

        slide = prs.slides.add_slide(blank_layout)
        slide.shapes.add_picture(str(img_path), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height)

    prs.save(str(output_pptx))
    return output_pptx, "Slides are image-based (text is not directly editable)."
