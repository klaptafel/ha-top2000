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
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import LiveTrack, async_fetch_live_tracks
from .chart_list import ChartListCache
from .const import DOMAIN, MAX_BROADCAST_DRIFT, UPDATE_INTERVAL
from .schedule import ScheduleCache
from .schedule_parser import ScheduleEntry
from .schedule_sync import calibrate_offset, current_entry_index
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
        self._schedule_cache = ScheduleCache(hass)
        # How far ahead/behind its own official schedule the broadcast is
        # currently running, see schedule_sync.calibrate_offset. Starts at
        # zero (assume on-schedule) until the first live reading calibrates
        # it, and persists unchanged across polls where the live feed
        # doesn't offer a fresh, plausible reading, so a frozen live feed
        # can't stall the countdown itself.
        self._broadcast_offset = timedelta()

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

        # Best-effort: a stale/unreachable top2k.nl or NPO schedule fetch
        # only degrades the "year"/trend fields (or, before the schedule's
        # very first successful fetch, leaves the sensor unavailable a poll
        # or two longer); it never takes the live feed itself down with it.
        await self._chart_cache.async_ensure_fresh()
        await self._schedule_cache.async_ensure_fresh()
        schedule = self._schedule_cache.sorted_by_broadcast_time
        if not schedule:
            return None

        self._recalibrate_offset(tracks[0])
        index = current_entry_index(schedule, self._broadcast_offset, dt_util.utcnow())
        if index is None:
            return None

        current_year = dt_util.now().year
        current = schedule[index]
        year, last_position, trend, trend_delta = await self._enrich(current.position, current_year)
        next_entry = schedule[index + 1] if index + 1 < len(schedule) else None
        return Top2000Data(
            position=current.position,
            title=current.title,
            artist=current.artist,
            year=year,
            cover_url=current.cover_url,
            last_position=last_position,
            trend=trend,
            trend_delta=trend_delta,
            from_dt=current.broadcast_at + self._broadcast_offset,
            until_dt=(next_entry.broadcast_at if next_entry else current.broadcast_at) + self._broadcast_offset,
            previous_songs=await self._songs_from_schedule(schedule, index, -1, current_year),
            next_songs=await self._songs_from_schedule(schedule, index, 1, current_year),
            songs_remaining=current.position,
            total_songs=self._schedule_cache.total,
        )

    def _recalibrate_offset(self, latest: LiveTrack) -> None:
        """Re-measure the broadcast's drift from schedule using the live
        feed's own report of what it thinks is currently playing. Looked up
        every poll (even while the live feed is frozen on the same stale
        reading) so the offset relaxes back towards zero drift on its own
        the moment NPO's live feed starts reporting fresh data again."""
        scheduled = self._schedule_cache.get(latest.position)
        if scheduled is None:
            return
        self._broadcast_offset = calibrate_offset(
            live_from=latest.from_dt,
            scheduled_at=scheduled.broadcast_at,
            previous_offset=self._broadcast_offset,
            max_drift=MAX_BROADCAST_DRIFT,
        )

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
                )
            )
            i += step
        return songs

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
