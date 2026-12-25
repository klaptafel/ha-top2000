"""Shared constants for the Top2000 integration."""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "top2000"

NPO_LIVE_URL = "https://www.nporadio2.nl/api/miniplayer/info?channel=npo-radio-2"
TOP2K_LIST_URL = "https://www.top2k.nl/lijst"
# Chart slug confirmed live (2026-12-25) on cmsChartEditionPositions.cmsChartEditions.cmsCharts.slug,
# the only reliable signal that NPO Radio 2 is airing the Top 2000 specifically, not some other show.
TOP2000_CHART_SLUG = "top-2000"

UPDATE_INTERVAL = timedelta(seconds=30)
CHART_LIST_MAX_AGE = timedelta(hours=24)
