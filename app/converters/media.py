"""Audio/video converter (MP4/video to MP3) using ffmpeg."""

from __future__ import annotations

from pathlib import Path

from app.config import find_binary
from app.converters.base import ConversionError, run_subprocess


def convert_video_to_mp3(input_media: Path, output_mp3: Path) -> Path:
    """Extract audio from a video file as an MP3 using ffmpeg."""
    ffmpeg = find_binary("ffmpeg")
    if not ffmpeg:
        raise ConversionError(
            "ffmpeg is not installed on this machine.",
            status_code=503,
        )

    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_media),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "2",
        str(output_mp3),
    ]
    run_subprocess(cmd)

    if not output_mp3.exists() or output_mp3.stat().st_size == 0:
        raise ConversionError("ffmpeg could not extract audio from this file.", status_code=422)
    return output_mp3
