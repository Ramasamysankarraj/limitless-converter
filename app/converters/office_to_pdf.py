"""Office documents (Word, PowerPoint, Excel) to PDF (LibreOffice with pure-Python fallback)."""

from __future__ import annotations

from pathlib import Path
from fpdf import FPDF
import docx
import openpyxl
from pptx import Presentation

from app.config import find_binary
from app.converters.base import ConversionError, run_subprocess


def _safe_latin(text: str) -> str:
    """Replace characters unsupported by built-in PDF Helvetica font."""
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _docx_to_pdf_fallback(input_path: Path, output_pdf: Path) -> Path:
    doc = docx.Document(str(input_path))
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)

    for para in doc.paragraphs:
        txt = _safe_latin(para.text.strip())
        if not txt:
            pdf.ln(4)
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading 1" in style_name or "title" in style_name:
            pdf.set_font("Helvetica", style="B", size=16)
            pdf.multi_cell(0, 8, txt)
            pdf.ln(2)
            pdf.set_font("Helvetica", size=11)
        elif "heading" in style_name:
            pdf.set_font("Helvetica", style="B", size=13)
            pdf.multi_cell(0, 7, txt)
            pdf.ln(1)
            pdf.set_font("Helvetica", size=11)
        else:
            pdf.multi_cell(0, 6, txt)
            pdf.ln(1)

    for table in doc.tables:
        pdf.ln(3)
        with pdf.table() as pdf_table:
            for row in table.rows:
                pdf_row = pdf_table.row()
                for cell in row.cells:
                    pdf_row.cell(_safe_latin(cell.text.strip()))
        pdf.ln(3)

    pdf.output(str(output_pdf))
    return output_pdf


def _xlsx_to_pdf_fallback(input_path: Path, output_pdf: Path) -> Path:
    wb = openpyxl.load_workbook(str(input_path), data_only=True)
    pdf = FPDF(orientation="L")
    pdf.set_auto_page_break(auto=True, margin=12)

    for sheet in wb.worksheets:
        pdf.add_page()
        pdf.set_font("Helvetica", style="B", size=13)
        pdf.cell(0, 8, _safe_latin(sheet.title), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font("Helvetica", size=9)

        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            pdf.cell(0, 6, "(Empty sheet)")
            continue
        max_cols = max(len(r) for r in rows)
        if max_cols == 0:
            continue
        with pdf.table() as pdf_table:
            for r in rows[:200]:
                pdf_row = pdf_table.row()
                for idx in range(max_cols):
                    val = r[idx] if idx < len(r) and r[idx] is not None else ""
                    pdf_row.cell(_safe_latin(str(val)))

    pdf.output(str(output_pdf))
    return output_pdf


def _pptx_to_pdf_fallback(input_path: Path, output_pdf: Path) -> Path:
    prs = Presentation(str(input_path))
    pdf = FPDF(orientation="L")
    pdf.set_auto_page_break(auto=True, margin=15)

    for idx, slide in enumerate(prs.slides, start=1):
        pdf.add_page()
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 6, f"Slide {idx}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(15, 23, 42)
        pdf.ln(2)

        first = True
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            txt = _safe_latin(shape.text_frame.text.strip())
            if not txt:
                continue
            if first:
                pdf.set_font("Helvetica", style="B", size=16)
                pdf.multi_cell(0, 8, txt)
                pdf.ln(3)
                pdf.set_font("Helvetica", size=12)
                first = False
            else:
                pdf.multi_cell(0, 7, txt)
                pdf.ln(2)

    pdf.output(str(output_pdf))
    return output_pdf


def convert_office_to_pdf(input_path: Path, output_dir: Path) -> Path:
    """Convert .docx/.pptx/.xlsx to PDF via LibreOffice, or pure-Python fallback."""
    soffice = find_binary("soffice", "libreoffice")
    if soffice:
        user_profile = output_dir / "lo_profile"
        user_profile.mkdir(parents=True, exist_ok=True)
        cmd = [
            soffice,
            "--headless",
            f"-env:UserInstallation=file:///{user_profile.as_posix()}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(input_path),
        ]
        run_subprocess(cmd)
        expected_pdf = output_dir / f"{input_path.stem}.pdf"
        if not expected_pdf.exists():
            raise ConversionError("LibreOffice did not produce a PDF file.", status_code=422)
        return expected_pdf

    ext = input_path.suffix.lower()
    out_pdf = output_dir / f"{input_path.stem}.pdf"
    try:
        if ext == ".docx":
            return _docx_to_pdf_fallback(input_path, out_pdf)
        if ext == ".xlsx":
            return _xlsx_to_pdf_fallback(input_path, out_pdf)
        if ext == ".pptx":
            return _pptx_to_pdf_fallback(input_path, out_pdf)
    except Exception as exc:
        raise ConversionError(f"Could not convert {ext} file to PDF: {exc}", status_code=422) from exc

    raise ConversionError(
        f"'{ext}' requires LibreOffice on the server. Pure-Python mode supports .docx, .xlsx, and .pptx.",
        status_code=503,
    )
