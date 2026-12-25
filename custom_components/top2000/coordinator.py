"""Polls NPO Radio 2's live feed every 30s and combines it with top2k.nl's
cached chart list + per-song detail to build the data the sensor exposes.

Uses HA's standard DataUpdateCoordinator, unlike ha-update-manager's own
hand-rolled coordinator (which reacts to other entities' state_changed
events, not applicable here), this integration polls a single external URL
on a fixed interval, which is exactly what DataUpdateCoordinator is for.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import LiveTrack, async_fetch_live_tracks
from .chart_list import ChartListCache
from .const import DOMAIN, UPDATE_INTERVAL
from .song_detail import SongDetailCache
from .trend import compute_trend

_LOGGER = logging.getLogger(__name__)

# How many previous/upcoming songs the sensor always carries in its
# attributes; the card's own previous_count/next_count settings just
# slice these lists, so they can never ask for more than this. NPO's live
# feed only ever remembers the last 3 track plays (current + 2 previous);
# beyond that, previous songs fall back to the same position-arithmetic
# top2k.nl lookup used for upcoming songs (see _previous_songs).
MAX_PREVIOUS_SONGS = 20
MAX_NEXT_SONGS = 20


@dataclass
class SongInfo:
    position: int
    title: str
    artist: str
    year: int | None
    # Derived from top2k.nl's own per-song ranking history (song_detail.py)
    # by position -> song_id -> /api/song/{id}, the same way for every
    # displayed song: previous, current and upcoming alike. None only
    # when that lookup fails (song_id unknown, or the API call itself
    # failed), never guessed.
    last_position: int | None = None
    trend: str | None = None
    trend_delta: int | None = None


@dataclass
class Top2000Data:
    position: int
    title: str
    artist: str
    year: int | None
    cover_url: str | None
    last_position: int | None
    trend: str | None
    trend_delta: int | None
    from_dt: datetime
    until_dt: datetime
    previous_songs: list[SongInfo]
    next_songs: list[SongInfo]
    songs_remaining: int
    total_songs: int


class Top2000Coordinator(DataUpdateCoordinator[Top2000Data | None]):
    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self._chart_cache = ChartListCache(hass)
        self._song_detail_cache = SongDetailCache(hass)

    async def _async_update_data(self) -> Top2000Data | None:
        try:
            tracks = await async_fetch_live_tracks(self.hass)
        except Exception as err:
            raise UpdateFailed(f"Could not reach NPO Radio 2's live feed: {err}") from err

        # Empty list = Top 2000 just isn't the chart airing right now,
        # the normal state 51 weeks a year, not a fetch failure, so the
        # entity should go quietly unavailable rather than log an error.
        if not tracks:
            return None

        # Best-effort: a stale/unreachable top2k.nl only degrades the
        # "year"/trend fields and the upcoming-songs list, it never takes
        # the live position/cover/current+previous-song data down with it.
        await self._chart_cache.async_ensure_fresh()
        current_year = dt_util.now().year

        current = tracks[0]
        year, last_position, trend, trend_delta = await self._enrich(current.position, current_year)
        return Top2000Data(
            position=current.position,
            title=current.title,
            artist=current.artist,
            year=year,
            cover_url=current.cover_url,
            last_position=last_position,
            trend=trend,
            trend_delta=trend_delta,
            from_dt=current.from_dt,
            until_dt=current.until_dt,
            previous_songs=await self._previous_songs(tracks, current_year),
            next_songs=await self._next_songs(current.position, current_year),
            songs_remaining=current.position,
            total_songs=self._chart_cache.total,
        )

    async def _enrich(self, position: int, current_year: int) -> tuple[int | None, int | None, str | None, int | None]:
        """year, last_position, trend, trend_delta for one position, via
        top2k.nl's song_id lookup + per-song ranking history. Falls back to
        the chart list's own scraped year (no trend) if the song_id is
        unknown or the detail API call fails."""
        entry = self._chart_cache.get(position)
        if entry is None:
            return None, None, None, None
        detail = await self._song_detail_cache.async_get(entry.song_id)
        if detail is None:
            return entry.year, None, None, None
        trend, trend_delta = compute_trend(position, detail.rankings, current_year)
        return detail.year, detail.rankings.get(current_year - 1), trend, trend_delta

    async def _previous_songs(self, tracks: list[LiveTrack], current_year: int) -> list[SongInfo]:
        """Title/artist straight from the live feed (authoritative,
        realtime) for whichever previous tracks it still remembers (up to
        2, that's all NPO's feed ever returns); year/trend enriched via
        top2k.nl's per-song detail, same as every other displayed song.
        Beyond that, falls back to the same position-arithmetic top2k.nl
        lookup _next_songs uses, assuming strictly sequential play."""
        songs = []
        for track in tracks[1 : 1 + MAX_PREVIOUS_SONGS]:
            year, last_position, trend, trend_delta = await self._enrich(track.position, current_year)
            songs.append(
                SongInfo(
                    position=track.position,
                    title=track.title,
                    artist=track.artist,
                    year=year,
                    last_position=last_position,
                    trend=trend,
                    trend_delta=trend_delta,
                )
            )

        last_known_position = songs[-1].position if songs else tracks[0].position
        offset = 1
        # A single unparsable row in the chart list shouldn't truncate the
        # rest of the list (same tolerance as _next_songs' own "continue");
        # the offset bound just keeps this from looping forever if the
        # cache is mostly empty.
        while len(songs) < MAX_PREVIOUS_SONGS and offset <= MAX_PREVIOUS_SONGS * 10:
            position = last_known_position + offset
            offset += 1
            entry = self._chart_cache.get(position)
            if entry is None:
                continue
            year, last_position, trend, trend_delta = await self._enrich(position, current_year)
            songs.append(
                SongInfo(
                    position=position,
                    title=entry.title,
                    artist=entry.artist,
                    year=year,
                    last_position=last_position,
                    trend=trend,
                    trend_delta=trend_delta,
                )
            )
        return songs

    async def _next_songs(self, current_position: int, current_year: int) -> list[SongInfo]:
        """Nothing in NPO's own feed looks ahead at all: every upcoming
        song comes entirely from the cached chart list + per-song detail,
        assuming the countdown plays strictly in descending order (verified
        earlier against a live position snapshot)."""
        songs = []
        for offset in range(1, MAX_NEXT_SONGS + 1):
            position = current_position - offset
            if position < 1:
                break
            entry = self._chart_cache.get(position)
            if entry is None:
                continue
            year, last_position, trend, trend_delta = await self._enrich(position, current_year)
            songs.append(
                SongInfo(
                    position=position,
                    title=entry.title,
                    artist=entry.artist,
                    year=year,
                    last_position=last_position,
                    trend=trend,
                    trend_delta=trend_delta,
                )
            )
        return songs
