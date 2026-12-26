from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from schedule_parser import ScheduleEntry  # noqa: E402
from schedule_sync import calibrate_offset, current_entry_index  # noqa: E402

MAX_DRIFT = timedelta(minutes=45)


def _at(hour, minute=0):
    return datetime(2026, 12, 26, hour, minute, tzinfo=timezone.utc)


def _entry(position, hour, minute=0):
    return ScheduleEntry(position=position, title=f"Song {position}", artist="Artist", cover_url=None, broadcast_at=_at(hour, minute))


def test_calibrate_offset_measures_drift():
    offset = calibrate_offset(
        live_from=_at(17, 40), scheduled_at=_at(17, 30), previous_offset=timedelta(), max_drift=MAX_DRIFT
    )
    assert offset == timedelta(minutes=10)


def test_calibrate_offset_rejects_implausible_reading():
    # The live feed claims the broadcast is running 3 hours ahead of
    # schedule, further than max_drift allows: keep the old offset instead.
    offset = calibrate_offset(
        live_from=_at(20, 30),
        scheduled_at=_at(17, 30),
        previous_offset=timedelta(minutes=5),
        max_drift=MAX_DRIFT,
    )
    assert offset == timedelta(minutes=5)


def test_calibrate_offset_accepts_reading_within_max_drift():
    offset = calibrate_offset(
        live_from=_at(18, 10), scheduled_at=_at(17, 30), previous_offset=timedelta(), max_drift=MAX_DRIFT
    )
    assert offset == timedelta(minutes=40)


def test_current_entry_index_picks_last_entry_that_has_started():
    schedule = [_entry(1470, 17, 0), _entry(1469, 17, 30), _entry(1468, 18, 0)]
    index = current_entry_index(schedule, offset=timedelta(), now=_at(17, 45))
    assert index == 1


def test_current_entry_index_applies_offset():
    schedule = [_entry(1470, 17, 0), _entry(1469, 17, 30), _entry(1468, 18, 0)]
    # Real time is 17:45, but the broadcast is running 20 minutes behind
    # schedule (songs start later in reality than planned, a positive
    # offset), so only the 17:00 entry has actually aired yet.
    index = current_entry_index(schedule, offset=timedelta(minutes=20), now=_at(17, 45))
    assert index == 0


def test_current_entry_index_none_before_first_entry_airs():
    schedule = [_entry(1470, 17, 0)]
    index = current_entry_index(schedule, offset=timedelta(), now=_at(16, 0))
    assert index is None


def test_current_entry_index_empty_schedule():
    assert current_entry_index([], offset=timedelta(), now=_at(17, 0)) is None
