"""Shared converter exceptions and subprocess helpers."""

from __future__ import annotations

import subprocess
from app.config import CONVERSION_TIMEOUT_SECONDS


class ConversionError(Exception):
    """Raised when a file cannot be converted or input is invalid."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def run_subprocess(cmd: list[str], timeout: int = CONVERSION_TIMEOUT_SECONDS) -> subprocess.CompletedProcess[str]:
    """Execute an external converter command with a strict timeout."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(
            f"Conversion timed out after {timeout} seconds. Try a smaller file.",
            status_code=504,
        ) from exc
    except OSError as exc:
        raise ConversionError(f"Failed to launch converter tool: {exc}", status_code=500) from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "Unknown tool error").strip()
        raise ConversionError(f"Conversion failed: {detail[:300]}", status_code=422)
    return result
