"""Office documents (Word, PowerPoint, Excel) to PDF using LibreOffice headless."""

from __future__ import annotations

from pathlib import Path

from app.config import find_binary
from app.converters.base import ConversionError, run_subprocess


def convert_office_to_pdf(input_path: Path, output_dir: Path) -> Path:
    """Convert .docx/.pptx/.xlsx (and legacy/ODF variants) to PDF via LibreOffice."""
    soffice = find_binary("soffice", "libreoffice")
    if not soffice:
        raise ConversionError(
            "LibreOffice is not installed on this machine. "
            "Install LibreOffice or run via Docker to convert Word/PowerPoint/Excel files to PDF.",
            status_code=503,
        )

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
