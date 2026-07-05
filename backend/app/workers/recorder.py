"""Radio stream recorder: capture a short snippet and fingerprint it.

Uses ffmpeg to pull ``recorder_snippet_seconds`` of audio from a station's
stream URL into a temp file, then Chromaprint (fpcalc) to fingerprint it.
Requires ``ffmpeg`` and ``fpcalc`` (libchromaprint-tools) on the worker image.
"""
from __future__ import annotations

import subprocess
import tempfile
import uuid
from pathlib import Path

from app.config import settings
from app.services import fingerprint as fp
from app.services import storage


def record_snippet(stream_url: str, seconds: int | None = None) -> bytes | None:
    """Record ``seconds`` of a stream to memory. Returns None on failure."""
    seconds = seconds or settings.recorder_snippet_seconds
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "snippet.mp3"
        cmd = [
            "ffmpeg", "-y", "-i", stream_url,
            "-t", str(seconds), "-acodec", "libmp3lame", "-ac", "1", "-ar", "22050",
            str(out),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=seconds + 30, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            return None
        return out.read_bytes() if out.exists() else None


def capture_and_fingerprint(stream_url: str) -> tuple[str, str] | None:
    """Record a snippet, store it, and fingerprint it.

    Returns ``(fp_hash, snippet_uri)`` or None if capture/fingerprint failed.
    """
    audio = record_snippet(stream_url)
    if not audio:
        return None
    key = f"snippets/{uuid.uuid4()}.mp3"
    uri = storage.put_object(key, audio, content_type="audio/mpeg")

    # Fingerprint the stored local copy.
    local_path = storage.get_local_path(key)
    result = fp.fingerprint_file(local_path)
    if not result:
        return None
    return result.fp_hash, uri
