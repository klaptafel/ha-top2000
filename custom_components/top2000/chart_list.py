"""Fetch and cache top2k.nl's full, static Top 2000 ranked list.

Fills in the two gaps NPO's own live feed (api.py) can't: a song's release
year, and title/artist/year for not-yet-played ("upcoming") positions,
since NPO's feed only ever reports the last 3 tracks actually played, never
ahead of time.

Not an official source (a fan site, no NPO affiliation); robots.txt
allows scraping for all user agents (checked 2026-12-25). If the page is
ever redesigned, only this file's parsing breaks; the live position/trend/
cover/current+previous-song data from api.py keeps working independently,
so a refresh failure here is logged and swallowed, not raised.
"""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .chart_parser import ChartEntry, parse_chart_list
from .const import CHART_LIST_MAX_AGE, TOP2K_LIST_URL

_LOGGER = logging.getLogger(__name__)


class ChartListCache:
    """In-memory cache of the current year's full ranked list, refetched
    once a day (or if the calendar year rolls over mid-process) rather than
    on every 30s coordinator poll, since the list itself doesn't change
    during the broadcast week.

    `top2k.nl/lijst` (no year suffix) always serves the current year's list,
    confirmed live: `/lijst/2026` 301-redirects back to plain `/lijst`,
    only *past* years get their own `/lijst/{year}` path. So the current
    year never needs to be put in the URL.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._entries: dict[int, ChartEntry] = {}
        self._fetched_at: datetime | None = None
        self._fetched_year: int | None = None

    @property
    def total(self) -> int:
        return len(self._entries)

    def get(self, position: int) -> ChartEntry | None:
        return self._entries.get(position)

    async def async_ensure_fresh(self) -> None:
        now = dt_util.utcnow()
        current_year = dt_util.now().year
        if (
            self._fetched_at is not None
            and self._fetched_year == current_year
            and now - self._fetched_at < CHART_LIST_MAX_AGE
        ):
            return
        try:
            entries = await self._async_fetch()
        except Exception:  # noqa: BLE001 a scrape-source outage shouldn't take the live sensor down with it
            _LOGGER.warning(
                "Could not refresh the full Top 2000 list from top2k.nl; keeping the previous cached list, if any",
                exc_info=True,
            )
            return
        if entries:
            self._entries = entries
            self._fetched_at = now
            self._fetched_year = current_year

    async def _async_fetch(self) -> dict[int, ChartEntry]:
        session = async_get_clientsession(self._hass)
        async with session.get(TOP2K_LIST_URL, timeout=10) as response:
            response.raise_for_status()
            body = await response.text()
        return parse_chart_list(body)
