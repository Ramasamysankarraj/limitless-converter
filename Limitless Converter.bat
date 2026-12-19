@echo off
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Setting up Limitless Converter for first run...
    python -m venv venv
    if errorlevel 1 (
        echo Python 3.11+ is required. Please install Python from python.org.
        pause
        exit /b 1
    )
    "venv\Scripts\python.exe" -m pip install --upgrade pip
    "venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo Failed to install dependencies.
        pause
        exit /b 1
    )
)

if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" "desktop_app.py"
) else (
    start "" "venv\Scripts\python.exe" "desktop_app.py"
)
