"""Automated tests for Student File Converter."""

from __future__ import annotations

import io
import os
import time
from pathlib import Path

import img2pdf
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.cleanup import cleanup_expired_jobs, create_job_dir
from app.main import app

client = TestClient(app)


def _make_png_bytes(color: tuple[int, int, int] = (40, 120, 220)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (200, 120), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes(num_pages: int = 2) -> bytes:
    writer = PdfWriter()
    for _ in range(num_pages):
        # Build a tiny single-page PDF from a PNG so it has valid page content
        png_bytes = _make_png_bytes()
        page_pdf = img2pdf.convert(png_bytes)
        reader = PdfReader(io.BytesIO(page_pdf))
        writer.add_page(reader.pages[0])
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_index_and_capabilities():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Limitless Converter" in resp.text

    cap = client.get("/api/capabilities")
    assert cap.status_code == 200
    data = cap.json()
    assert "tools" in data
    assert data["limits"]["max_file_mb"] == 25


def test_images_to_pdf_and_a4():
    img1 = _make_png_bytes((255, 0, 0))
    img2 = _make_png_bytes((0, 255, 0))
    resp = client.post(
        "/api/convert/images-to-pdf",
        files=[
            ("files", ("note1.png", img1, "image/png")),
            ("files", ("note2.png", img2, "image/png")),
        ],
        data={"page_size": "a4"},
    )
    assert resp.status_code == 200
    reader = PdfReader(io.BytesIO(resp.content))
    assert len(reader.pages) == 2


def test_merge_and_split_pdf():
    pdf1 = _make_pdf_bytes(2)
    pdf2 = _make_pdf_bytes(1)

    merge_resp = client.post(
        "/api/convert/merge-pdf",
        files=[
            ("files", ("a.pdf", pdf1, "application/pdf")),
            ("files", ("b.pdf", pdf2, "application/pdf")),
        ],
    )
    assert merge_resp.status_code == 200
    merged_reader = PdfReader(io.BytesIO(merge_resp.content))
    assert len(merged_reader.pages) == 3

    split_resp = client.post(
        "/api/convert/split-pdf",
        files=[("files", ("merged.pdf", merge_resp.content, "application/pdf"))],
        data={"pages": "1, 3"},
    )
    assert split_resp.status_code == 200
    split_reader = PdfReader(io.BytesIO(split_resp.content))
    assert len(split_reader.pages) == 2

    bad_split = client.post(
        "/api/convert/split-pdf",
        files=[("files", ("merged.pdf", merge_resp.content, "application/pdf"))],
        data={"pages": "1-99"},
    )
    assert bad_split.status_code == 400


def test_rotate_and_compress_pdf():
    pdf = _make_pdf_bytes(2)
    rot_resp = client.post(
        "/api/convert/rotate-pdf",
        files=[("files", ("doc.pdf", pdf, "application/pdf"))],
        data={"angle": "90", "pages": "1"},
    )
    assert rot_resp.status_code == 200

    comp_resp = client.post(
        "/api/convert/compress-pdf",
        files=[("files", ("doc.pdf", pdf, "application/pdf"))],
        data={"level": "balanced"},
    )
    assert comp_resp.status_code == 200
    assert int(comp_resp.headers["X-Output-Size"]) > 0


def test_protect_and_unlock_pdf():
    pdf = _make_pdf_bytes(1)
    prot_resp = client.post(
        "/api/convert/protect-pdf",
        files=[("files", ("secret.pdf", pdf, "application/pdf"))],
        data={"password": "study123"},
    )
    assert prot_resp.status_code == 200
    assert PdfReader(io.BytesIO(prot_resp.content)).is_encrypted

    wrong_pw = client.post(
        "/api/convert/unlock-pdf",
        files=[("files", ("secret.pdf", prot_resp.content, "application/pdf"))],
        data={"password": "wrong"},
    )
    assert wrong_pw.status_code == 400

    unlock_resp = client.post(
        "/api/convert/unlock-pdf",
        files=[("files", ("secret.pdf", prot_resp.content, "application/pdf"))],
        data={"password": "study123"},
    )
    assert unlock_resp.status_code == 200
    assert not PdfReader(io.BytesIO(unlock_resp.content)).is_encrypted


def test_pdf_to_docx():
    pdf = _make_pdf_bytes(1)
    resp = client.post(
        "/api/convert/pdf-to-docx",
        files=[("files", ("assignment.pdf", pdf, "application/pdf"))],
    )
    assert resp.status_code == 200
    assert resp.content.startswith(b"PK")


def test_validation_rejects_bad_magic_and_corrupted():
    fake_pdf = client.post(
        "/api/convert/compress-pdf",
        files=[("files", ("fake.pdf", b"not a pdf at all", "application/pdf"))],
    )
    assert fake_pdf.status_code == 400

    corrupt_pdf = client.post(
        "/api/convert/compress-pdf",
        files=[("files", ("broken.pdf", b"%PDF-1.4\ncorrupted bytes", "application/pdf"))],
    )
    assert corrupt_pdf.status_code == 400


def test_pdf_to_images_and_pptx():
    import zipfile
    from pptx import Presentation

    pdf = _make_pdf_bytes(2)

    img_resp = client.post(
        "/api/convert/pdf-to-images",
        files=[("files", ("slides.pdf", pdf, "application/pdf"))],
        data={"img_format": "png", "dpi": "100"},
    )
    assert img_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(img_resp.content)) as zf:
        names = zf.namelist()
        assert len(names) == 2
        assert names[0].endswith(".png")

    pptx_resp = client.post(
        "/api/convert/pdf-to-pptx",
        files=[("files", ("slides.pdf", pdf, "application/pdf"))],
    )
    assert pptx_resp.status_code == 200
    prs = Presentation(io.BytesIO(pptx_resp.content))
    assert len(prs.slides) == 2


def test_office_to_pdf_and_pdf_to_excel():
    import docx
    import openpyxl
    from pptx import Presentation

    # DOCX -> PDF
    doc = docx.Document()
    doc.add_heading("Assignment 1", level=1)
    doc.add_paragraph("Student submission text.")
    docx_buf = io.BytesIO()
    doc.save(docx_buf)
    r_docx = client.post(
        "/api/convert/office-to-pdf",
        files=[("files", ("notes.docx", docx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
    )
    assert r_docx.status_code == 200
    assert r_docx.content.startswith(b"%PDF-")

    # XLSX -> PDF
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Subject", "Marks"])
    ws.append(["Math", 95])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)
    r_xlsx = client.post(
        "/api/convert/office-to-pdf",
        files=[("files", ("marks.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))],
    )
    assert r_xlsx.status_code == 200
    assert r_xlsx.content.startswith(b"%PDF-")

    # PPTX -> PDF
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Lecture 1"
    pptx_buf = io.BytesIO()
    prs.save(pptx_buf)
    r_pptx = client.post(
        "/api/convert/office-to-pdf",
        files=[("files", ("deck.pptx", pptx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.presentationml.presentation"))],
    )
    assert r_pptx.status_code == 200
    assert r_pptx.content.startswith(b"%PDF-")

    # PDF -> Excel (using generated table PDF from XLSX->PDF)
    r_excel = client.post(
        "/api/convert/pdf-to-excel",
        files=[("files", ("table.pdf", r_xlsx.content, "application/pdf"))],
    )
    assert r_excel.status_code == 200
    assert r_excel.content.startswith(b"PK")


def test_cleanup_expired_jobs():
    job = create_job_dir()
    old_time = time.time() - 700
    os.utime(job, (old_time, old_time))
    removed = cleanup_expired_jobs(max_age_seconds=600)
    assert removed >= 1
    assert not Path(job).exists()
