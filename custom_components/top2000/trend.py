"""Pure stijger/daler/gelijk/nieuw/terug calculation, with no Home
Assistant dependency (not even a relative import of this package's own
const.py, deliberately, so this module can be imported standalone in tests
without homeassistant installed, see tests/test_trend.py)."""
from __future__ import annotations

TREND_UP = "stijger"
TREND_DOWN = "daler"
TREND_SAME = "gelijk"
TREND_NEW = "nieuw"
TREND_RETURNING = "terug"


def compute_trend(position: int, rankings: dict[int, int], current_year: int) -> tuple[str, int | None]:
    """rankings is a song's full year -> position history (as returned by
    top2k.nl's /api/song/{id}, including the current year's own entry).
    Comparing against last year specifically distinguishes stijger/daler/
    gelijk; when last year is absent, any other prior year still present
    means the song is terug (charted before, just not last year), and no
    prior year at all means nieuw."""
    last_year = current_year - 1
    if last_year in rankings:
        delta = rankings[last_year] - position
        if delta > 0:
            return TREND_UP, delta
        if delta < 0:
            return TREND_DOWN, delta
        return TREND_SAME, 0
    if any(year < current_year for year in rankings):
        return TREND_RETURNING, None
    return TREND_NEW, None
