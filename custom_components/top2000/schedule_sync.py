"""Pure functions for working out "what's playing right now" from NPO's
own official broadcast schedule (schedule.py), with no Home Assistant
dependency, so they're directly testable without an HA install (see
tests/test_schedule_sync.py).

The live "miniplayer/info" feed is only ever used to measure how far
ahead/behind its own schedule the real broadcast is currently running (the
"offset"); the position shown is always read off the schedule itself,
shifted by that offset, never off the live feed's own reported position
directly. This is what keeps the countdown moving even while the live feed
is frozen on a stale reading (observed live for well over an hour,
2026-12-26): the offset measured the last time the live feed was trustworthy
stays in effect, and the clock does the rest.
"""
from __future__ import annotations

import bisect
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

# A lazy, type-checking-only import (like trend.py's own deliberate lack of
# any relative import), so this module stays importable standalone in tests
# without homeassistant installed and without needing this package's own
# import machinery.
if TYPE_CHECKING:
    from .schedule_parser import ScheduleEntry


def calibrate_offset(
    live_from: datetime,
    scheduled_at: datetime,
    previous_offset: timedelta,
    max_drift: timedelta,
) -> timedelta:
    """Re-measure the broadcast's drift from `scheduled_at` using the live
    feed's own reported start time for that same position. A reading that
    implies an implausibly large drift is rejected in favour of keeping
    `previous_offset`, so one bad or frozen reading can't throw the
    countdown off by more than `max_drift`."""
    candidate = live_from - scheduled_at
    if abs(candidate) > max_drift:
        return previous_offset
    return candidate


def current_entry_index(
    entries: list[ScheduleEntry], offset: timedelta, now: datetime
) -> int | None:
    """Index into `entries` (sorted ascending by broadcast_at) of whichever
    song is airing right now: the last one whose own scheduled time, shifted
    by `offset`, has already passed. None if the first entry hasn't aired
    yet, or the list is empty."""
    if not entries:
        return None
    adjusted_now = now - offset
    index = bisect.bisect_right([entry.broadcast_at for entry in entries], adjusted_now) - 1
    return index if index >= 0 else None
