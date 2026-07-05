"""Matching engine: resolve a detected play to a catalog track + rights-holders.

Two complementary signals are combined into a confidence score in [0, 1]:

* **Fingerprint distance** (radio) — authoritative when available. Converted to
  a similarity of ``1 - distance/threshold`` clamped to [0, 1].
* **Metadata fuzzy match** (streaming / RDS text) — rapidfuzz token-set ratio on
  normalized title and artist.

Decision policy:
* ``confidence >= auto_confirm_confidence`` → auto-match, no human needed.
* ``review_confidence_floor <= confidence < auto_confirm``  → best guess linked
  but flagged ``needs_review`` and pushed to the review queue.
* below floor → ``unmatched`` (still queued so nothing is silently dropped).

Ambiguity (two candidates within 0.05 confidence) always forces review even if
the top score is high, because paying the wrong rights-holder is the core
dispute risk this platform exists to prevent.
"""
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.airplay import Fingerprint, Play
from app.models.base import PlayMatchStatus
from app.models.catalog import Track
from app.models.review import MatchCandidate, ReviewItem
from app.services import fingerprint as fp
from app.services.text import normalize, strip_features


@dataclass
class ScoredCandidate:
    track_id: str
    confidence: float
    fingerprint_distance: float | None
    title_similarity: float | None
    artist_similarity: float | None
    method: str


def _fp_similarity(distance: float) -> float:
    thr = settings.fingerprint_match_threshold
    if distance >= 2 * thr:
        return 0.0
    return max(0.0, min(1.0, 1.0 - distance / (2 * thr)))


def _metadata_similarity(
    detected_title: str | None, detected_artist: str | None, track: Track
) -> tuple[float, float]:
    title_sim = 0.0
    if detected_title:
        dt = normalize(strip_features(detected_title))
        title_sim = fuzz.token_set_ratio(dt, track.normalized_title) / 100.0
    artist_sim = 0.0
    if detected_artist:
        da = normalize(detected_artist)
        artist_sim = fuzz.token_set_ratio(da, normalize(track.primary_artist_name)) / 100.0
    return title_sim, artist_sim


async def _score_by_fingerprint(
    db: AsyncSession, play: Play, fp_vector: list[int]
) -> list[ScoredCandidate]:
    result = await db.execute(select(Fingerprint))
    scored: list[ScoredCandidate] = []
    for ref in result.scalars().all():
        raw = fp.unpack_vector(ref.fp_vector) if ref.fp_vector else fp.decode_fp_hash(ref.fp_hash)
        dist = fp.compare(fp_vector, raw)
        conf = _fp_similarity(dist)
        if conf <= 0:
            continue
        scored.append(
            ScoredCandidate(
                track_id=str(ref.track_id),
                confidence=conf,
                fingerprint_distance=dist,
                title_similarity=None,
                artist_similarity=None,
                method="fingerprint",
            )
        )
    return scored


async def _score_by_metadata(db: AsyncSession, play: Play) -> list[ScoredCandidate]:
    # Prefilter: candidate tracks whose normalized title shares a token, else all.
    result = await db.execute(select(Track))
    scored: list[ScoredCandidate] = []
    for track in result.scalars().all():
        title_sim, artist_sim = _metadata_similarity(
            play.detected_title, play.detected_artist, track
        )
        if title_sim == 0 and artist_sim == 0:
            continue
        # Title dominates; artist confirms. Weighted blend.
        conf = 0.7 * title_sim + 0.3 * artist_sim if play.detected_artist else title_sim
        scored.append(
            ScoredCandidate(
                track_id=str(track.id),
                confidence=round(conf, 4),
                fingerprint_distance=None,
                title_similarity=round(title_sim, 4),
                artist_similarity=round(artist_sim, 4),
                method="metadata",
            )
        )
    return scored


async def match_play(db: AsyncSession, play: Play, fp_vector: list[int] | None = None) -> Play:
    """Score, rank, persist candidates, and set the play's match status.

    Mutates ``play`` in place and adds MatchCandidate / ReviewItem rows to the
    session. The caller is responsible for committing.
    """
    candidates: list[ScoredCandidate] = []
    if fp_vector:
        candidates = await _score_by_fingerprint(db, play, fp_vector)
    if not candidates:
        candidates = await _score_by_metadata(db, play)

    candidates.sort(key=lambda c: c.confidence, reverse=True)
    top = candidates[0] if candidates else None

    # Persist up to 5 candidates for auditability / reviewer context.
    for cand in candidates[:5]:
        db.add(
            MatchCandidate(
                play_id=play.id,
                track_id=cand.track_id,
                confidence=cand.confidence,
                fingerprint_distance=cand.fingerprint_distance,
                title_similarity=cand.title_similarity,
                artist_similarity=cand.artist_similarity,
                method=cand.method,
            )
        )

    if top is None:
        play.match_status = PlayMatchStatus.unmatched
        play.match_confidence = None
        db.add(
            ReviewItem(
                play_id=play.id,
                reason="no_candidate",
                detail="No catalog track produced any match signal.",
            )
        )
        return play

    ambiguous = (
        len(candidates) > 1
        and (candidates[0].confidence - candidates[1].confidence) < 0.05
        and candidates[1].confidence >= settings.review_confidence_floor
    )

    play.track_id = top.track_id
    play.match_confidence = top.confidence
    play.fingerprint_distance = top.fingerprint_distance

    if top.confidence >= settings.auto_confirm_confidence and not ambiguous:
        play.match_status = PlayMatchStatus.auto_matched
    elif top.confidence >= settings.review_confidence_floor:
        play.match_status = PlayMatchStatus.needs_review
        db.add(
            ReviewItem(
                play_id=play.id,
                track_id=top.track_id,
                reason="ambiguous_match" if ambiguous else "low_confidence",
                detail=(
                    f"Top confidence {top.confidence:.2f} via {top.method}."
                    + (" Multiple close candidates." if ambiguous else "")
                ),
            )
        )
    else:
        play.match_status = PlayMatchStatus.unmatched
        play.track_id = None
        db.add(
            ReviewItem(
                play_id=play.id,
                reason="low_confidence",
                detail=f"Best confidence {top.confidence:.2f} below floor.",
            )
        )
    return play
