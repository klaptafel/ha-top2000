"""Fetch and cache NPO Radio 2's own official broadcast schedule for the
current Top 2000 edition.

Needed because the separate live "miniplayer/info" feed (api.py) was
observed, live, to freeze on the same stale "current" track for well over
an hour (2026-12-26) while the broadcast itself clearly continued, making
it unsafe to trust directly for "what position is playing right now". This
schedule instead gives every position a fixed, officially planned
timestamp; schedule_sync.py uses it, together with a live-measured drift
offset, to work out the real current position from the clock alone, so a
frozen live feed can no longer stall the countdown.
"""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import NPO_SCHEDULE_URL_TEMPLATE, SCHEDULE_MAX_AGE
from .schedule_parser import ScheduleEntry, parse_schedule

_LOGGER = logging.getLogger(__name__)


class ScheduleCache:
    """Refetched once a day (or if the calendar year rolls over mid-process)
    rather than on every 30s coordinator poll, since the schedule itself
    doesn't change during the broadcast week."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._entries: dict[int, ScheduleEntry] = {}
        self._sorted: list[ScheduleEntry] = []
        self._fetched_at: datetime | None = None
        self._fetched_year: int | None = None

    @property
    def total(self) -> int:
        return len(self._entries)

    def get(self, position: int) -> ScheduleEntry | None:
        return self._entries.get(position)

    @property
    def sorted_by_broadcast_time(self) -> list[ScheduleEntry]:
        return self._sorted

    async def async_ensure_fresh(self) -> None:
        now = dt_util.utcnow()
        current_year = dt_util.now().year
        if (
            self._fetched_at is not None
            and self._fetched_year == current_year
            and now - self._fetched_at < SCHEDULE_MAX_AGE
        ):
            return
        try:
            entries = await self._async_fetch(current_year)
        except Exception:  # noqa: BLE001 an outage here shouldn't take the live sensor down with it
            _LOGGER.warning(
                "Could not refresh the Top 2000 broadcast schedule from NPO; keeping the previous cached schedule, if any",
                exc_info=True,
            )
            return
        if entries:
            self._entries = entries
            self._sorted = sorted(entries.values(), key=lambda e: e.broadcast_at)
            self._fetched_at = now
            self._fetched_year = current_year

    async def _async_fetch(self, year: int) -> dict[int, ScheduleEntry]:
        session = async_get_clientsession(self._hass)
        url = NPO_SCHEDULE_URL_TEMPLATE.format(year=year)
        async with session.get(url, timeout=10) as response:
            response.raise_for_status()
            payload = await response.json(content_type=None)
        return parse_schedule(payload)
