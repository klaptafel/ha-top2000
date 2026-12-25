"""Fetch NPO Radio 2's own live "now playing" endpoint.

Undocumented but public (confirmed live, 2026-12-25): a small Apollo/
GraphQL-shaped JSON blob backing the station's own miniplayer widget. Gives
the last 3 played tracks (newest first) and their current Top 2000 chart
position, but nothing forward-looking: no upcoming tracks, no release
year and no ranking history. See chart_list.py and song_detail.py for the
second data source that fills in those gaps.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import NPO_LIVE_URL, TOP2000_CHART_SLUG

_AMSTERDAM = ZoneInfo("Europe/Amsterdam")


@dataclass
class LiveTrack:
    position: int
    artist: str
    title: str
    cover_url: str | None
    from_dt: datetime
    until_dt: datetime


async def async_fetch_live_tracks(hass: HomeAssistant) -> list[LiveTrack]:
    """Return the Top 2000 track plays from NPO's live feed, newest first.

    Returns an empty list if Top 2000 isn't the chart currently airing
    (checked via cmsCharts.slug), that's the normal state 51 weeks a year,
    not an error. Same fetch pattern as ha-update-manager's
    community_votes_api.py: async_get_clientsession, 10s timeout,
    raise_for_status. A real fetch failure (timeout/5xx/DNS) propagates to
    the caller instead of being swallowed here.
    """
    session = async_get_clientsession(hass)
    async with session.get(NPO_LIVE_URL, timeout=10) as response:
        response.raise_for_status()
        payload: dict[str, Any] = await response.json(content_type=None)

    raw_tracks = payload.get("data", {}).get("radioTrackPlays", {}).get("data") or []
    tracks: list[LiveTrack] = []
    for raw in raw_tracks:
        positions = raw.get("cmsChartEditionPositions") or {}
        chart_slug = ((positions.get("cmsChartEditions") or {}).get("cmsCharts") or {}).get("slug")
        if chart_slug != TOP2000_CHART_SLUG:
            continue
        # This feed is undocumented, so skip a malformed entry instead of
        # letting one bad track take the whole fetch (and the sensor) down.
        if positions.get("position") is None or "from" not in raw or "until" not in raw:
            continue
        tracks.append(
            LiveTrack(
                position=int(positions["position"]),
                artist=raw.get("artist", ""),
                title=raw.get("song", ""),
                cover_url=(raw.get("radioTracks") or {}).get("coverUrl"),
                from_dt=_parse_local_dt(raw["from"]),
                until_dt=_parse_local_dt(raw["until"]),
            )
        )
    return tracks


def _parse_local_dt(value: str) -> datetime:
    """NPO's "from"/"until" strings carry no timezone, confirmed live
    (2026-12-25) against the actual wall-clock time that they're Europe/
    Amsterdam local time, not UTC."""
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=_AMSTERDAM)
