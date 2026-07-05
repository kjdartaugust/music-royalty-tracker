"""Text normalization helpers used across catalog + matching."""
from __future__ import annotations

import re
import unicodedata

_FEAT_RE = re.compile(r"\s*[\(\[]?\s*(feat\.?|ft\.?|featuring|with)\b.*", re.IGNORECASE)
_NONWORD_RE = re.compile(r"[^a-z0-9\s]")
_WS_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lowercase, strip accents/punctuation, collapse whitespace."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = _NONWORD_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def strip_features(title: str) -> str:
    """Drop trailing 'feat. X' style annotations from a title."""
    return _FEAT_RE.sub("", title).strip()


def extract_featured_artists(text: str) -> list[str]:
    """Pull featured artist names out of a 'feat. A & B' style string."""
    m = re.search(r"(feat\.?|ft\.?|featuring|with)\s+(.+)", text, re.IGNORECASE)
    if not m:
        return []
    tail = re.sub(r"[\)\]]", "", m.group(2))
    parts = re.split(r"\s*(?:,|&|/| and )\s*", tail)
    return [p.strip() for p in parts if p.strip()]
