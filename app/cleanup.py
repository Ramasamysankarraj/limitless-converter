"""Temporary job folder management and automatic cleanup."""

from __future__ import annotations

import asyncio
import shutil
import time
import uuid
from pathlib import Path

from app.config import CLEANUP_TTL_SECONDS, TEMP_ROOT


def create_job_dir() -> Path:
    """Create a unique temporary directory for a single conversion request."""
    TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    job_dir = TEMP_ROOT / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir


def remove_job_dir(job_dir: Path) -> None:
    """Delete a job directory immediately, ignoring missing paths."""
    shutil.rmtree(job_dir, ignore_errors=True)


def cleanup_expired_jobs(max_age_seconds: int = CLEANUP_TTL_SECONDS) -> int:
    """Delete any job directories older than max_age_seconds. Returns count removed."""
    if not TEMP_ROOT.exists():
        return 0
    now = time.time()
    removed = 0
    for entry in TEMP_ROOT.iterdir():
        if not entry.is_dir():
            continue
        try:
            age = now - entry.stat().st_mtime
            if age > max_age_seconds:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


async def periodic_cleanup_loop(interval_seconds: int = 120) -> None:
    """Background coroutine that periodically purges expired temp folders."""
    while True:
        try:
            cleanup_expired_jobs()
        except Exception:
            pass
        await asyncio.sleep(interval_seconds)
