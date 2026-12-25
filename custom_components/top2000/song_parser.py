"""Pure parsing of top2k.nl's /api/song/{id} JSON payload, with no Home
Assistant dependency, so it's directly testable without an HA install (see
tests/test_song_parser.py). song_detail.py wraps this with the actual HTTP
fetch + in-memory cache."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SongDetail:
    song_id: int
    title: str
    artist: str
    year: int
    genre: str | None
    cover_url: str | None
    # year -> position, includes the current year's own entry.
    rankings: dict[int, int]


def parse_song_detail(payload: dict) -> SongDetail:
    artists = ", ".join(a["artist_name"] for a in payload.get("artists", []))
    return SongDetail(
        song_id=payload["song_id"],
        title=payload["song_name"],
        artist=artists,
        year=payload["year"],
        genre=payload.get("genre"),
        # cover_album.url is a Spotify album *webpage*, not an image; only
        # cover_url itself is an actual image URL.
        cover_url=payload.get("cover_url"),
        rankings={int(year): position for year, position in payload.get("rankings", {}).items()},
    )
