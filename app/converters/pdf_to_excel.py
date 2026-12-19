"""PDF tables to Excel (.xlsx) converter using pdfplumber + openpyxl."""

from __future__ import annotations

from pathlib import Path
import openpyxl
import pdfplumber

from app.converters.base import ConversionError


def convert_pdf_to_excel(input_pdf: Path, output_xlsx: Path) -> tuple[Path, str | None]:
    """Extract tables from a PDF and write each table to its own sheet in an Excel workbook."""
    wb = openpyxl.Workbook()
    # Remove default sheet after adding extracted tables
    default_sheet = wb.active
    table_count = 0

    try:
        with pdfplumber.open(str(input_pdf)) as pdf:
            for page_idx, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables, start=1):
                    if not table:
                        continue
                    table_count += 1
                    sheet_name = f"Page{page_idx}_T{t_idx}"[:31]
                    ws = wb.create_sheet(title=sheet_name)
                    for row in table:
                        ws.append([cell if cell is not None else "" for cell in row])
    except Exception as exc:
        raise ConversionError(f"Could not extract tables from PDF: {exc}", status_code=422) from exc

    if table_count == 0:
        raise ConversionError(
            "No tables were detected in this PDF. Table extraction works best on clean, bordered tables.",
            status_code=422,
        )

    wb.remove(default_sheet)
    wb.save(str(output_xlsx))
    return output_xlsx, "Results are best for clean, bordered tables."
