"""Fetch and cache per-song detail from top2k.nl's own /api/song/{id}.

This is the real JSON API behind top2k.nl's rendered pages (found embedded
as a hydration payload in a song page's HTML), a stabler contract than
parsing rendered markup, and it carries each song's full year-by-year
ranking history, which is what makes a real stijger/daler/nieuw/terug
distinction possible for every displayed song, not just the current one
(NPO's own feed only ever gives last year's position, and only for
currently/recently playing tracks).

Cached forever per process lifetime, never refetched, since a song's history
doesn't change during the broadcast week, and the set of displayed
positions mostly overlaps poll to poll (previous/current/next window
shifts by one song every few minutes), so this keeps actual request volume
to roughly one new call per song transition rather than ~13 every 30s.
"""
from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .song_parser import SongDetail, parse_song_detail

_LOGGER = logging.getLogger(__name__)

_SONG_API_URL = "https://www.top2k.nl/api/song/{song_id}"


class SongDetailCache:
    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._cache: dict[int, SongDetail] = {}

    async def async_get(self, song_id: int) -> SongDetail | None:
        if song_id in self._cache:
            return self._cache[song_id]
        try:
            detail = await self._async_fetch(song_id)
        except Exception:  # noqa: BLE001 a scrape-source outage shouldn't take the live sensor down with it
            _LOGGER.warning("Could not fetch song detail for top2k.nl song %s", song_id, exc_info=True)
            return None
        self._cache[song_id] = detail
        return detail

    async def _async_fetch(self, song_id: int) -> SongDetail:
        session = async_get_clientsession(self._hass)
        async with session.get(_SONG_API_URL.format(song_id=song_id), timeout=10) as response:
            response.raise_for_status()
            payload = await response.json(content_type=None)
        return parse_song_detail(payload)
