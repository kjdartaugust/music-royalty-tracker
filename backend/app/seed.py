"""Idempotent demo seed: users, catalog, stations, rates, and sample plays.

Runs the real async match → accrue pipeline so the dashboard shows realistic
data immediately after ``python -m app.seed``. Uses synthetic Chromaprint
vectors (deterministic integer arrays) so fingerprint matching is exercised
without needing real audio or ffmpeg.

Default credentials (change in production):
    admin@royalty.local / admin-pass-123
    reviewer@royalty.local / reviewer-pass-123
    recorder@royalty.local / recorder-service-pass   (worker service account)
    ama@royalty.local / artist-pass-123              (artist, scoped to Ama)
"""
from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.models.airplay import Fingerprint, Play, Station
from app.models.base import (
    ContributorRole,
    PlayMatchStatus,
    SourceType,
    UserRole,
)
from app.models.catalog import Artist, RightsHolder, Track, TrackContributor
from app.models.royalty import RoyaltyRate
from app.models.user import User
from app.services import fingerprint as fp
from app.services.matching import match_play
from app.services.royalty import accrue_for_play
from app.services.text import normalize

RNG = random.Random(42)


def synthetic_fp(seed: int, length: int = 120) -> list[int]:
    """Deterministic pseudo-fingerprint vector for a track."""
    r = random.Random(seed)
    return [r.getrandbits(32) for _ in range(length)]


def noisy(vector: list[int], bit_flips: int = 40) -> list[int]:
    """Return a copy with a few bits flipped to simulate a real airplay snippet."""
    r = random.Random(RNG.random())
    out = list(vector)
    for _ in range(bit_flips):
        i = r.randrange(len(out))
        out[i] ^= 1 << r.randrange(32)
    return out


async def get_or_create(session, model, defaults=None, **filters):
    existing = (await session.execute(select(model).filter_by(**filters))).scalar_one_or_none()
    if existing:
        return existing, False
    obj = model(**filters, **(defaults or {}))
    session.add(obj)
    await session.flush()
    return obj, True


async def seed() -> None:
    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        # --- Users ---
        users = {
            "admin@royalty.local": (UserRole.admin, "admin-pass-123", "Platform Admin"),
            "reviewer@royalty.local": (UserRole.reviewer, "reviewer-pass-123", "Match Reviewer"),
            "recorder@royalty.local": (UserRole.reviewer, "recorder-service-pass", "Recorder Service"),
        }
        for email, (role, pw, name) in users.items():
            await get_or_create(
                db, User, email=email,
                defaults={"hashed_password": hash_password(pw), "role": role, "full_name": name},
            )

        # --- Artists ---
        artist_names = ["Sarkodie", "Ama Serwaa", "King Promise", "Gyakie", "Black Sherif"]
        artists: dict[str, Artist] = {}
        for name in artist_names:
            a, _ = await get_or_create(
                db, Artist, name=name,
                defaults={"normalized_name": normalize(name), "country": "GH"},
            )
            artists[name] = a

        # Link an artist user scoped to "Ama Serwaa"
        await get_or_create(
            db, User, email="ama@royalty.local",
            defaults={
                "hashed_password": hash_password("artist-pass-123"),
                "role": UserRole.artist,
                "full_name": "Ama Serwaa",
                "artist_id": artists["Ama Serwaa"].id,
            },
        )

        # --- Rights holders (one per artist + a label + a producer) ---
        holders: dict[str, RightsHolder] = {}
        for name, artist in artists.items():
            rh, _ = await get_or_create(
                db, RightsHolder, name=name,
                defaults={"kind": "artist", "artist_id": artist.id},
            )
            holders[name] = rh
        label, _ = await get_or_create(db, RightsHolder, name="Accra Sounds Ltd", defaults={"kind": "label"})
        producer, _ = await get_or_create(db, RightsHolder, name="Beatz GH", defaults={"kind": "publisher"})

        # --- Tracks with splits + fingerprints ---
        catalog = [
            ("Country Side", "Sarkodie", [("Sarkodie", ContributorRole.primary, 60),
                                          ("Accra Sounds Ltd", ContributorRole.label, 25),
                                          ("Beatz GH", ContributorRole.producer, 15)]),
            ("Adom", "Ama Serwaa", [("Ama Serwaa", ContributorRole.primary, 70),
                                    ("Beatz GH", ContributorRole.producer, 30)]),
            ("Terminator", "King Promise", [("King Promise", ContributorRole.primary, 80),
                                            ("Accra Sounds Ltd", ContributorRole.label, 20)]),
            ("Forever", "Gyakie", [("Gyakie", ContributorRole.primary, 100)]),
            ("Kwaku the Traveller", "Black Sherif", [("Black Sherif", ContributorRole.primary, 55),
                                                     ("Ama Serwaa", ContributorRole.featured, 20),
                                                     ("Beatz GH", ContributorRole.producer, 25)]),
        ]
        tracks: dict[str, Track] = {}
        for idx, (title, primary, splits) in enumerate(catalog):
            existing = (
                await db.execute(select(Track).where(Track.normalized_title == normalize(title)))
            ).scalar_one_or_none()
            if existing:
                tracks[title] = existing
                continue
            track = Track(
                title=title, normalized_title=normalize(title), primary_artist_name=primary,
                duration_seconds=180 + idx * 10, release_year=2024,
            )
            for holder_name, role, pct in splits:
                rh = holders.get(holder_name) or (label if holder_name == "Accra Sounds Ltd" else producer)
                art = artists.get(holder_name)
                track.contributors.append(
                    TrackContributor(
                        rights_holder_id=rh.id, artist_id=art.id if art else None,
                        role=role, split_percent=pct,
                    )
                )
            db.add(track)
            await db.flush()
            # reference fingerprint
            vec = synthetic_fp(1000 + idx)
            db.add(
                Fingerprint(
                    track_id=track.id, fp_hash=f"synthetic:{idx}",
                    fp_vector=fp.pack_vector(vec), duration_seconds=track.duration_seconds,
                )
            )
            tracks[title] = track

        # --- Stations ---
        radio_stations = [
            ("YFM Accra", "Accra", "Greater Accra", 5.56, -0.20),
            ("Hitz FM", "Accra", "Greater Accra", 5.60, -0.19),
            ("Luv FM", "Kumasi", "Ashanti", 6.69, -1.62),
        ]
        stations: list[Station] = []
        for name, city, region, lat, lon in radio_stations:
            s, _ = await get_or_create(
                db, Station, name=name,
                defaults={
                    "source_type": SourceType.radio, "city": city, "region": region,
                    "latitude": lat, "longitude": lon,
                    "stream_url": f"http://example.com/streams/{normalize(name).replace(' ', '-')}",
                },
            )
            stations.append(s)
        for platform in ("audiomack", "boomplay", "spotify"):
            await get_or_create(
                db, Station, name=f"{platform.title()} GH",
                defaults={"source_type": SourceType.stream, "platform": platform, "city": "National"},
            )

        # --- Rate cards ---
        await get_or_create(db, RoyaltyRate, source_type=SourceType.radio, station_id=None,
                            defaults={"amount_per_play": 0.35, "currency": "GHS"})
        await get_or_create(db, RoyaltyRate, source_type=SourceType.stream, station_id=None,
                            defaults={"amount_per_play": 0.012, "currency": "GHS"})

        await db.commit()

        # --- Sample plays through the real pipeline (only if none exist) ---
        existing_plays = (await db.execute(select(Play).limit(1))).scalar_one_or_none()
        if existing_plays is None:
            track_list = list(tracks.values())
            now = datetime.now(UTC)
            for day in range(14):
                for _ in range(RNG.randint(4, 9)):
                    track = RNG.choice(track_list)
                    station = RNG.choice(stations)
                    ref_vec = synthetic_fp(1000 + track_list.index(track))
                    play = Play(
                        station_id=station.id, source_type=SourceType.radio,
                        played_at=now - timedelta(days=day, minutes=RNG.randint(0, 1400)),
                        play_count=1, match_status=PlayMatchStatus.unmatched,
                        detected_title=track.title, detected_artist=track.primary_artist_name,
                    )
                    db.add(play)
                    await db.flush()
                    await match_play(db, play, fp_vector=noisy(ref_vec))
                    if play.match_status == PlayMatchStatus.auto_matched:
                        await accrue_for_play(db, play)
            await db.commit()

    print("Seed complete. Login as admin@royalty.local / admin-pass-123")


if __name__ == "__main__":
    asyncio.run(seed())
