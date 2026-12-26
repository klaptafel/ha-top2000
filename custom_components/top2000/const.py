"""Shared constants for the Top2000 integration."""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "top2000"

NPO_LIVE_URL = "https://www.nporadio2.nl/api/miniplayer/info?channel=npo-radio-2"
# NPO's own official per-position broadcast schedule for one year's edition,
# confirmed live (2026-12-26): all 2000 positions with their planned
# on-air timestamp, title, artist and cover art. Used instead of the live
# feed's own reported position, which was observed to freeze on a stale
# track for well over an hour (schedule_sync.py).
NPO_SCHEDULE_URL_TEMPLATE = "https://www.nporadio2.nl/api/charts/npo-radio-2-top-2000-van-{year}-12-25"
TOP2K_LIST_URL = "https://www.top2k.nl/lijst"
# Chart slug confirmed live (2026-12-25) on cmsChartEditionPositions.cmsChartEditions.cmsCharts.slug,
# the only reliable signal that NPO Radio 2 is airing the Top 2000 specifically, not some other show.
TOP2000_CHART_SLUG = "top-2000"

UPDATE_INTERVAL = timedelta(seconds=30)
CHART_LIST_MAX_AGE = timedelta(hours=24)
SCHEDULE_MAX_AGE = timedelta(hours=24)
# A live-feed reading implying a bigger drift than this from the official
# schedule is rejected as implausible (schedule_sync.calibrate_offset),
# keeping the last known-good offset instead of letting one bad reading
# throw the whole countdown off.
MAX_BROADCAST_DRIFT = timedelta(minutes=45)
