"""Fetches who presents when from NPO Radio 2's own (undocumented but public)
broadcasts feed, and combines it with the announced roster."""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import BROADCASTS_MAX_AGE, NPO_BROADCASTS_URL
from .dj_schedule import DJBlock, block_at, merge, parse_broadcasts, roster

_LOGGER = logging.getLogger(__name__)


class DJCache:
    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._blocks: list[DJBlock] = []
        self._year: int | None = None
        self._attempted_at: datetime | None = None

    def at(self, moment: datetime) -> DJBlock | None:
        return block_at(self._blocks, moment)

    async def async_ensure_fresh(self, year: int) -> None:
        if self._year != year:
            self._year = year
            self._blocks = roster(year)
        now = dt_util.utcnow()
        if self._attempted_at is not None and now - self._attempted_at < BROADCASTS_MAX_AGE:
            return
        # Also after a failure: the roster is good enough until the next hour.
        self._attempted_at = now
        try:
            session = async_get_clientsession(self._hass)
            async with session.get(NPO_BROADCASTS_URL, timeout=10) as response:
                response.raise_for_status()
                feed = parse_broadcasts(await response.json(content_type=None))
        except Exception as err:  # noqa: BLE001 the DJ is a nice extra, never worth losing the sensor over
            _LOGGER.debug("Could not fetch the DJ schedule: %s", err)
            return
        # Onto the previous result, so blocks the feed has dropped stay known.
        self._blocks = merge(self._blocks, feed)
