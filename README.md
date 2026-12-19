# Limitless Converter

A free, private, all-in-one file conversion web app and browser extension (built with FastAPI and open-source tools).

## Features
- **Phase 1:** PDF to Word (`.docx`), Office (`.docx`/`.pptx`/`.xlsx`) to PDF, Images (JPG/PNG/HEIC) to PDF, Merge PDFs, Split/Extract pages, Compress PDF
- **Phase 2:** PDF to PowerPoint, PDF tables to Excel, PDF to Images (ZIP), OCR (searchable PDF), Rotate PDF
- **Phase 3:** Protect/Unlock PDF, HEIC to JPG, MP4 to MP3

## Quick Start (Offline Desktop App — Windows)

Double-click `Limitless Converter.bat` to launch Limitless Converter as a standalone offline desktop window (no internet or terminal needed). Closing the window automatically stops the local server.

## Quick Start (Local Web Server)

```powershell
cd student-converter
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

Open http://localhost:8000 in your browser.

## Docker (Includes LibreOffice, Tesseract, Ghostscript, Poppler, ffmpeg)

```bash
docker build -t student-converter .
docker run -p 8000:8000 student-converter
```

## Running Tests

```powershell
.\venv\Scripts\pytest.exe -v
```
