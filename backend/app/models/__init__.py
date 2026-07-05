"""SQLAlchemy models. Import all so metadata + Alembic autogenerate see them."""
from app.models.airplay import Fingerprint, Play, Station  # noqa: F401
from app.models.catalog import (  # noqa: F401
    Artist,
    RightsHolder,
    Track,
    TrackContributor,
)
from app.models.review import MatchCandidate, ReviewItem  # noqa: F401
from app.models.royalty import RoyaltyLedgerEntry, RoyaltyRate  # noqa: F401
from app.models.user import User  # noqa: F401

__all__ = [
    "User",
    "Artist",
    "RightsHolder",
    "Track",
    "TrackContributor",
    "Station",
    "Play",
    "Fingerprint",
    "MatchCandidate",
    "ReviewItem",
    "RoyaltyRate",
    "RoyaltyLedgerEntry",
]
