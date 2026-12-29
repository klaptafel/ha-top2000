"""Pure parsing of NPO's own broadcast-schedule JSON (one year's Top 2000
edition: every position's planned on-air time, title, artist and cover
art), with no Home Assistant dependency, so it's directly testable without
an HA install (see tests/test_schedule_parser.py). schedule.py wraps this
with the actual HTTP fetch + in-memory cache."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class ScheduleEntry:
    position: int
    title: str
    artist: str
    cover_url: str | None
    broadcast_at: datetime


def clean_title(title: str) -> str:
    """Drops NPO's "(Albumversie)" label. Labels that name a different
    recording, such as "(Live)", stay."""
    return title.replace(" (Albumversie)", "").replace(" Albumversie)", ")").strip()


def parse_schedule(payload: dict) -> dict[int, ScheduleEntry]:
    entries: dict[int, ScheduleEntry] = {}
    for raw in payload.get("positions") or []:
        position = (raw.get("position") or {}).get("current")
        broadcast_ms = raw.get("broadcastUnixTime")
        track = raw.get("track") or {}
        title = track.get("title")
        artist = track.get("artist")
        # NPO's own schedule is a structured API, not scraped markup, but
        # it's still undocumented, so skip a malformed entry rather than
        # letting one bad row take the whole fetch down.
        if position is None or broadcast_ms is None or not title or not artist:
            continue
        entries[position] = ScheduleEntry(
            position=position,
            title=clean_title(title),
            artist=artist,
            cover_url=track.get("coverUrl"),
            broadcast_at=datetime.fromtimestamp(broadcast_ms / 1000, tz=timezone.utc),
        )
    return entries
