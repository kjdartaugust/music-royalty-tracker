"""Unit tests for matching scoring helpers (no DB required)."""
from app.models.catalog import Track
from app.services.matching import _fp_similarity, _metadata_similarity
from app.services.text import normalize


def _track(title, artist):
    return Track(
        title=title,
        normalized_title=normalize(title),
        primary_artist_name=artist,
    )


def test_fp_similarity_monotonic():
    assert _fp_similarity(0.0) == 1.0
    assert _fp_similarity(0.15) < 1.0
    assert _fp_similarity(1.0) == 0.0


def test_metadata_exact_title_and_artist():
    t = _track("Country Side", "Sarkodie")
    title_sim, artist_sim = _metadata_similarity("Country Side", "Sarkodie", t)
    assert title_sim == 1.0
    assert artist_sim == 1.0


def test_metadata_handles_feature_suffix():
    t = _track("Adom", "Ama Serwaa")
    title_sim, _ = _metadata_similarity("Adom (feat. King Promise)", "Ama Serwaa", t)
    assert title_sim >= 0.9


def test_metadata_mismatch_low():
    t = _track("Forever", "Gyakie")
    title_sim, artist_sim = _metadata_similarity("Terminator", "King Promise", t)
    assert title_sim < 0.5
    assert artist_sim < 0.5
