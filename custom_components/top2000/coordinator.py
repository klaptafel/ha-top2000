"""Polls NPO Radio 2's live feed every 30s and combines it with NPO's own
official broadcast schedule plus top2k.nl's per-song detail to build the
data the sensor exposes.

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

from .api import async_fetch_live_tracks
from .chart_list import ChartListCache
from .const import DOMAIN, UPDATE_INTERVAL
from .dj_schedule import DJBlock
from .djs import DJCache
from .schedule import ScheduleCache
from .schedule_parser import ScheduleEntry
from .schedule_sync import BroadcastClock, edition_year, is_broadcast_season
from .song_detail import SongDetailCache
from .trend import compute_trend

_LOGGER = logging.getLogger(__name__)

# How many previous/upcoming songs the sensor always carries in its
# attributes; the card's own previous_count/next_count settings just
# slice these lists, so they can never ask for more than this.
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
    # Set on the first song of a new hour.
    new_hour: int | None = None


@dataclass
class DJSpan:
    """One DJ's block, and which of the displayed positions fall in it."""

    block: DJBlock
    first: int
    last: int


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
    presenter: str | None
    new_hour: int | None
    dj_blocks: list[DJSpan]


class Top2000Coordinator(DataUpdateCoordinator[Top2000Data | None]):
    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self._chart_cache = ChartListCache(hass)
        self._song_detail_cache = SongDetailCache(hass)
        self._schedule_cache = ScheduleCache(hass)
        self._dj_cache = DJCache(hass)
        self._clock = BroadcastClock()
        self._live_feed_ok = True

    async def _async_update_data(self) -> Top2000Data | None:
        now = dt_util.utcnow()
        # Off air is the normal state 51 weeks a year, not a failure, so the
        # entity goes quietly unavailable rather than log an error.
        if not is_broadcast_season(now):
            return None

        year = edition_year(now)
        await self._schedule_cache.async_ensure_fresh(year)
        schedule = self._schedule_cache.sorted_by_broadcast_time
        if not schedule:
            raise UpdateFailed("NPO Radio 2's broadcast schedule is not available")
        self._clock.set_schedule(schedule)
        if self._clock.current_index(now) is None:
            return None

        await self._async_calibrate()
        index = self._clock.current_index(now)
        if index is None:
            return None

        # Best-effort: without these only the year, trend or DJ is missing.
        await self._chart_cache.async_ensure_fresh(year)
        await self._dj_cache.async_ensure_fresh(year)

        current = schedule[index]
        song_year, last_position, trend, trend_delta = await self._enrich(current.position, year)
        previous_songs = await self._songs_from_schedule(schedule, index, -1, year)
        next_songs = await self._songs_from_schedule(schedule, index, 1, year)
        dj = self._dj_cache.at(self._clock.expected_start(index))
        return Top2000Data(
            position=current.position,
            title=current.title,
            artist=current.artist,
            year=song_year,
            cover_url=current.cover_url or await self._fallback_cover(current.position),
            last_position=last_position,
            trend=trend,
            trend_delta=trend_delta,
            from_dt=self._clock.expected_start(index),
            until_dt=self._clock.until(index),
            previous_songs=previous_songs,
            next_songs=next_songs,
            songs_remaining=current.position,
            total_songs=self._schedule_cache.total,
            presenter=dj.presenter if dj else None,
            new_hour=self._clock.new_hour(index),
            dj_blocks=self._dj_spans(schedule, index - len(previous_songs), index + len(next_songs)),
        )

    async def _async_calibrate(self) -> None:
        """An outage of the live feed is no reason to stop: the schedule and
        the last measured offset carry on."""
        try:
            tracks = await async_fetch_live_tracks(self.hass)
        except Exception as err:  # noqa: BLE001 see above
            if self._live_feed_ok:
                _LOGGER.warning("Could not reach NPO Radio 2's live feed, continuing on the schedule: %s", err)
            self._live_feed_ok = False
            return
        self._live_feed_ok = True
        self._clock.calibrate(tracks)

    def _dj_spans(self, schedule: list[ScheduleEntry], first: int, last: int) -> list[DJSpan]:
        """In order of broadcast. Songs without a known DJ are in no span."""
        spans: list[DJSpan] = []
        for i in range(first, last + 1):
            block = self._dj_cache.at(self._clock.expected_start(i))
            if block is None:
                continue
            position = schedule[i].position
            if spans and spans[-1].block == block:
                spans[-1].last = position
            else:
                spans.append(DJSpan(block, position, position))
        return spans

    async def _songs_from_schedule(
        self, schedule: list[ScheduleEntry], index: int, step: int, current_year: int
    ) -> list[SongInfo]:
        """Walks the schedule outward from `index` (step=-1 for previous,
        step=+1 for next), closest song first. Unlike the live feed (which
        only ever remembers the last 3 track plays), the schedule covers
        every position, so previous and next songs are both plain schedule
        lookups now, no position-arithmetic fallback needed."""
        limit = MAX_PREVIOUS_SONGS if step < 0 else MAX_NEXT_SONGS
        songs = []
        i = index + step
        while 0 <= i < len(schedule) and len(songs) < limit:
            entry = schedule[i]
            year, last_position, trend, trend_delta = await self._enrich(entry.position, current_year)
            songs.append(
                SongInfo(
                    position=entry.position,
                    title=entry.title,
                    artist=entry.artist,
                    year=year,
                    last_position=last_position,
                    trend=trend,
                    trend_delta=trend_delta,
                    new_hour=self._clock.new_hour(i),
                )
            )
            i += step
        return songs

    async def _fallback_cover(self, position: int) -> str | None:
        """NPO has no cover for some songs, top2k.nl usually does. Already
        cached by _enrich, so this costs no extra request."""
        entry = self._chart_cache.get(position)
        detail = await self._song_detail_cache.async_get(entry.song_id) if entry else None
        return detail.cover_url if detail else None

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
