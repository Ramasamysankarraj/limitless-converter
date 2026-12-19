"""PDF to PowerPoint (.pptx) converter using PyMuPDF + python-pptx."""

from __future__ import annotations

from pathlib import Path
import pymupdf
from pptx import Presentation
from pptx.util import Inches

from app.converters.base import ConversionError


def convert_pdf_to_pptx(input_pdf: Path, output_pptx: Path, work_dir: Path | None = None) -> tuple[Path, str]:
    """Render each PDF page as an image slide in a PowerPoint deck."""
    target_dir = work_dir or output_pptx.parent
    try:
        doc = pymupdf.open(str(input_pdf))
    except Exception as exc:
        raise ConversionError("Could not read PDF. Ensure it is not corrupted or locked.") from exc

    try:
        if doc.needs_pass:
            raise ConversionError("This PDF is password-protected. Unlock it first.")
        if len(doc) == 0:
            raise ConversionError("No pages found in PDF.")

        prs = Presentation()
        blank_layout = prs.slide_layouts[6]

        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=150, alpha=False)
            img_path = target_dir / f"slide_{idx:03d}.png"
            pix.save(str(img_path))

            if idx == 1:
                width_in = 10.0
                height_in = width_in * (pix.height / max(pix.width, 1))
                prs.slide_width = Inches(width_in)
                prs.slide_height = Inches(height_in)

            slide = prs.slides.add_slide(blank_layout)
            slide.shapes.add_picture(
                str(img_path),
                Inches(0),
                Inches(0),
                width=prs.slide_width,
                height=prs.slide_height,
            )

        prs.save(str(output_pptx))
    finally:
        doc.close()

    return output_pptx, "Slides are image-based (text is not directly editable)."
