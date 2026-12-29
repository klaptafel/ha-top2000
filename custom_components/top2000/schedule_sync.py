"""Works out what is on air from NPO's own broadcast schedule plus a measured
offset, with no Home Assistant dependency, so it's directly testable without
an HA install (see tests/test_schedule_sync.py).

The live feed is never trusted for the position itself: it has been seen
frozen on an old track for over an hour. It only tells how far the broadcast
runs behind (positive) or ahead of schedule. When the feed freezes or drops
out, the schedule plus the last offset carries on.
"""
from __future__ import annotations

import bisect
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

# Type-checking only, so this module stays importable standalone in tests.
if TYPE_CHECKING:
    from .api import LiveTrack
    from .schedule_parser import ScheduleEntry

AMSTERDAM = ZoneInfo("Europe/Amsterdam")

# A reading further off schedule than this is ignored.
MAX_DRIFT = timedelta(minutes=45)
# Limits how long a single reading can hold the position, in case the feed
# sends a nonsense end time.
MAX_TRACK_LENGTH = timedelta(minutes=15)
# Shown as on air this long before the first song and after the last one.
EDGE_GRACE = timedelta(minutes=30)


def edition_year(now: datetime) -> int:
    """The chart of one December stays the latest one until the next, also
    just after midnight on New Year's Eve."""
    local = now.astimezone(AMSTERDAM)
    return local.year if local.month == 12 else local.year - 1


def is_broadcast_season(now: datetime) -> bool:
    """Whether anything can be on air at all: 24 December to 1 January. The
    rest of the year there is no reason to ask any server anything."""
    local = now.astimezone(AMSTERDAM)
    return (local.month == 12 and local.day >= 24) or (local.month == 1 and local.day == 1)


class BroadcastClock:
    def __init__(self) -> None:
        self.offset = timedelta()
        self._entries: list[ScheduleEntry] = []
        self._starts: list[datetime] = []
        self._index: dict[int, int] = {}
        self._anchor: LiveTrack | None = None

    def set_schedule(self, entries: list[ScheduleEntry]) -> None:
        """`entries` sorted by broadcast_at. Keeps the measured offset."""
        if entries is self._entries:
            return
        self._entries = entries
        self._starts = [entry.broadcast_at for entry in entries]
        self._index = {entry.position: i for i, entry in enumerate(entries)}

    def calibrate(self, tracks: list[LiveTrack]) -> None:
        """Measures the offset again. Keeps the previous one when the reading
        has no plausible track.

        The feed sometimes repeats an older track as its newest one. The
        countdown never goes back, so the track furthest along wins."""
        best: tuple[int, LiveTrack, timedelta] | None = None
        for track in tracks:
            index = self._index.get(track.position)
            if index is None:
                continue
            drift = track.from_dt - self._starts[index]
            if abs(drift) > MAX_DRIFT:
                continue
            # The same song twice: its first start is the real one.
            if best is None or index > best[0] or (index == best[0] and track.from_dt < best[1].from_dt):
                best = (index, track, drift)
        if best is not None:
            _, self._anchor, self.offset = best

    def expected_start(self, index: int) -> datetime:
        return self._starts[index] + self.offset

    def current_index(self, now: datetime) -> int | None:
        """Index into the schedule of the song on air. None before the first
        song and after the broadcast has ended."""
        if not self._entries or now >= self._end() + EDGE_GRACE:
            return None
        # The schedule can run ahead of a song that is still playing. An end
        # time is soon in the past, so a frozen feed can't hold this.
        anchor = self._anchor
        if anchor is not None and anchor.position in self._index and anchor.from_dt <= now < self._hold_end(anchor):
            return self._index[anchor.position]
        if now < self.expected_start(0) - EDGE_GRACE:
            return None
        return max(0, bisect.bisect_right(self._starts, now - self.offset) - 1)

    def until(self, index: int) -> datetime:
        end = self.expected_start(index + 1) if index + 1 < len(self._entries) else self._end()
        anchor = self._anchor
        if anchor is not None and anchor.position == self._entries[index].position:
            end = max(end, self._hold_end(anchor))
        return end

    def new_hour(self, index: int) -> int | None:
        """The hour that starts with this song."""
        if index == 0:
            return None
        before, hour = (self.expected_start(i).astimezone(AMSTERDAM).hour for i in (index - 1, index))
        return hour if hour != before else None

    @staticmethod
    def _hold_end(track: LiveTrack) -> datetime:
        return min(track.until_dt, track.from_dt + MAX_TRACK_LENGTH)

    def _end(self) -> datetime:
        """The schedule has no end time for number 1. The broadcast ends at
        midnight, plus whatever it runs behind."""
        last = self._starts[-1].astimezone(AMSTERDAM)
        midnight = datetime.combine(last.date() + timedelta(days=1), time(), AMSTERDAM)
        return midnight + max(timedelta(), self.offset)
