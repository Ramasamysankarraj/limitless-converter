"""PDF tables to Excel (.xlsx) converter using pdfplumber + openpyxl."""

from __future__ import annotations

from pathlib import Path
import openpyxl
import pdfplumber

from app.converters.base import ConversionError


def convert_pdf_to_excel(input_pdf: Path, output_xlsx: Path) -> tuple[Path, str | None]:
    """Extract tables (bordered or whitespace-aligned) from a PDF into an Excel workbook."""
    wb = openpyxl.Workbook()
    default_sheet = wb.active
    table_count = 0
    used_fallback = False

    try:
        with pdfplumber.open(str(input_pdf)) as pdf:
            # 1. Try bordered tables first
            for page_idx, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables, start=1):
                    if not table:
                        continue
                    table_count += 1
                    ws = wb.create_sheet(title=f"Page{page_idx}_T{t_idx}"[:31])
                    for row in table:
                        ws.append([cell if cell is not None else "" for cell in row])

            # 2. Fall back to whitespace-aligned tables if no bordered tables found
            if table_count == 0:
                used_fallback = True
                for page_idx, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables(
                        {"vertical_strategy": "text", "horizontal_strategy": "text"}
                    ) or []
                    for t_idx, table in enumerate(tables, start=1):
                        if not table:
                            continue
                        table_count += 1
                        ws = wb.create_sheet(title=f"Page{page_idx}_T{t_idx}"[:31])
                        for row in table:
                            ws.append([cell if cell is not None else "" for cell in row])

            # 3. Final fallback: export extracted text lines into sheets
            if table_count == 0:
                for page_idx, page in enumerate(pdf.pages, start=1):
                    text = (page.extract_text() or "").strip()
                    if not text:
                        continue
                    table_count += 1
                    ws = wb.create_sheet(title=f"Page{page_idx}_Text"[:31])
                    for line in text.splitlines():
                        ws.append([line])
    except Exception as exc:
        raise ConversionError(f"Could not extract tables from PDF: {exc}", status_code=422) from exc

    if table_count == 0:
        raise ConversionError(
            "No extractable tables or text were found in this PDF (it may be a scanned image).",
            status_code=422,
        )

    wb.remove(default_sheet)
    wb.save(str(output_xlsx))
    note = (
        "No bordered tables found; extracted text-aligned rows."
        if used_fallback
        else "Results are best for clean, bordered tables."
    )
    return output_xlsx, note
