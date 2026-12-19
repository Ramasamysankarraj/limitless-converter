# Limitless Converter

**Free, private, all-in-one file converter** for documents, images, slides, tables, and audio — built with FastAPI and open-source tools. No ads, no watermarks, no sign-ups, and files are deleted automatically right after conversion.

---

## Why Limitless Converter?

- **Private by design:** Every upload runs in an isolated temporary folder and is deleted immediately after download (or within 10 minutes at most).
- **Works offline:** Run it as a standalone Windows desktop app, a local web app, a Chrome/Edge extension, or a Docker container.
- **Modular:** Each converter lives in its own module under `app/converters/`, making it easy to extend.

---

## Supported Conversions

| Category | Tools |
|---|---|
| **PDF Essentials** | PDF → Word (`.docx`), Merge PDFs, Split / Extract pages, Compress PDF, Rotate PDF, Protect / Unlock PDF |
| **Office & Documents** | Word / PowerPoint / Excel → PDF (`.docx`, `.pptx`, `.xlsx`, `.odt`, `.odp`, `.ods`) |
| **Images** | Images (JPG, PNG, WEBP, HEIC) → PDF (Fit or A4), HEIC → JPG, PDF → Images (PNG/JPG ZIP) |
| **Data, Slides & OCR** | PDF → PowerPoint (`.pptx`), PDF Tables → Excel (`.xlsx`), OCR (Scanned PDF/Image → Searchable PDF) |
| **Audio / Video** | MP4 / MOV / MKV / WEBM → MP3 |

---

## Getting Started

### 1. Offline Desktop App (Windows — Easiest)
Double-click **`Limitless Converter.bat`** in the project folder.
- Starts the local server automatically on `127.0.0.1`
- Opens a clean standalone app window (no browser tabs or terminal needed)
- Stops the server automatically when you close the window

### 2. Local Web Server (Development)
```powershell
cd student-converter
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```
Open **http://127.0.0.1:8000** in your browser.

### 3. Chrome / Edge Browser Extension
1. Make sure the local server (or your hosted server) is running.
2. Open `chrome://extensions` (or `edge://extensions`) and enable **Developer mode**.
3. Click **Load unpacked** and select the `extension/` folder.
4. Pin **Limitless Converter** to your toolbar to convert files from any tab.

### 4. Docker (Recommended for All System Tools)
Some conversions require system binaries (**LibreOffice** for Office → PDF, **Poppler** for PDF → Images/PPTX, **Tesseract** for OCR, **Ghostscript** for strong PDF compression, and **ffmpeg** for MP4 → MP3). Docker bundles all of them together:

```bash
docker build -t limitless-converter .
docker run -p 8000:8000 limitless-converter
```

---

## How It Works

```text
Pick a tool  ──▶  Upload file(s)  ──▶  Validate type, size & magic bytes
                                                    │
                                                    ▼
Download result  ◀──  Auto-delete temp folder  ◀──  Convert in isolated folder (60s timeout)
```

---

## Project Structure

```text
student-converter/
├── app/
│   ├── main.py              # FastAPI routes, rate limiting, validation & CORS
│   ├── config.py            # Upload limits, magic-byte checks & tool detection
│   ├── cleanup.py           # Per-request temp folders & auto-cleanup
│   ├── converters/          # Modular converters (one file per tool group)
│   └── static/              # Web UI (HTML, CSS, JS)
├── extension/               # Chrome / Edge Manifest V3 extension
├── tests/                   # Pytest suite
├── desktop_app.py           # Offline Windows desktop launcher
├── Limitless Converter.bat  # One-click Windows launcher
├── Dockerfile               # Full container with all system dependencies
└── requirements.txt
```

---

## Running Tests

```powershell
.\venv\Scripts\python.exe -m pytest -v
```
