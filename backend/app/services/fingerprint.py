"""Audio fingerprinting via Chromaprint (fpcalc).

The catalog stores a compressed Chromaprint fingerprint per reference track.
Recorder workers fingerprint short station snippets the same way, and the
matcher compares them.

Chromaprint fingerprints are variable-length arrays of 32-bit integers. We
compare two fingerprints by aligning their overlapping region and computing the
average normalized Hamming distance across the 32 bits of each integer — a
distance of 0 is identical, ~0.5 is random. A distance below
``settings.fingerprint_match_threshold`` is treated as a strong match.

If ``fpcalc`` / pyacoustid is unavailable (e.g. in CI without ffmpeg), the
functions degrade gracefully and callers fall back to metadata matching.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from app.config import settings

try:  # optional heavy deps
    import acoustid  # type: ignore

    _HAS_ACOUSTID = True
except Exception:  # pragma: no cover - env dependent
    _HAS_ACOUSTID = False


@dataclass
class FingerprintResult:
    fp_hash: str  # base64-encoded compressed chromaprint
    raw: list[int]  # decoded 32-bit integer vector
    duration: int


def fingerprint_file(path: str) -> FingerprintResult | None:
    """Fingerprint an audio file. Returns None if fpcalc/ffmpeg unavailable."""
    if not _HAS_ACOUSTID:
        return None
    try:
        duration, fp = acoustid.fingerprint_file(path, force_fpcalc=True)
        raw = list(acoustid.chromaprint.decode_fingerprint(fp)[0])
        return FingerprintResult(fp_hash=fp.decode(), raw=raw, duration=int(duration))
    except Exception:  # pragma: no cover - env dependent
        return None


def decode_fp_hash(fp_hash: str) -> list[int]:
    """Decode a stored base64 chromaprint hash into its integer vector."""
    if not _HAS_ACOUSTID:
        return []
    try:
        return list(acoustid.chromaprint.decode_fingerprint(fp_hash.encode())[0])
    except Exception:
        return []


def pack_vector(raw: list[int]) -> bytes:
    return struct.pack(f"<{len(raw)}I", *(v & 0xFFFFFFFF for v in raw))


def unpack_vector(blob: bytes) -> list[int]:
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}I", blob))


def _popcount(x: int) -> int:
    return bin(x & 0xFFFFFFFF).count("1")


def compare(a: list[int], b: list[int], max_offset: int = 20) -> float:
    """Return best normalized Hamming distance in [0, 1] over aligned overlaps.

    Tries small offsets to tolerate the recorder snippet starting mid-track.
    Lower is better; 0.0 means identical.
    """
    if not a or not b:
        return 1.0
    best = 1.0
    for offset in range(-max_offset, max_offset + 1):
        if offset >= 0:
            xa, xb = a[offset:], b
        else:
            xa, xb = a, b[-offset:]
        n = min(len(xa), len(xb))
        if n < 8:  # too little overlap to trust
            continue
        bit_errors = sum(_popcount(xa[i] ^ xb[i]) for i in range(n))
        dist = bit_errors / (n * 32)
        best = min(best, dist)
    return best


def is_match(distance: float) -> bool:
    return distance <= settings.fingerprint_match_threshold
