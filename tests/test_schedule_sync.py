from collections import namedtuple
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from schedule_parser import ScheduleEntry  # noqa: E402
from schedule_sync import AMSTERDAM, BroadcastClock, edition_year, is_broadcast_season  # noqa: E402

Track = namedtuple("Track", "position from_dt until_dt")


def at(hour, minute=0, day=26):
    return datetime(2026, 12, day, hour, minute, tzinfo=AMSTERDAM)


def new_year(hour, minute=0):
    return datetime(2027, 1, 1, hour, minute, tzinfo=AMSTERDAM)


def live(position, start, minutes=4):
    return Track(position, start, start + timedelta(minutes=minutes))


def clock(*entries):
    result = BroadcastClock()
    result.set_schedule([ScheduleEntry(p, f"Song {p}", "Artist", None, start) for p, start in entries])
    return result


def three():
    return clock((1470, at(17)), (1469, at(17, 30)), (1468, at(18)))


def test_measures_drift():
    c = three()
    c.calibrate([live(1469, at(17, 40))])
    assert c.offset == timedelta(minutes=10)
    c.calibrate([live(1469, at(18, 10))])
    assert c.offset == timedelta(minutes=40)


def test_implausible_reading_keeps_previous_offset():
    c = three()
    c.calibrate([live(1469, at(17, 35))])
    for tracks in ([live(1469, at(20, 30))], [live(7, at(17, 30))], []):
        c.calibrate(tracks)
        assert c.offset == timedelta(minutes=5)


def test_repeated_older_track_does_not_go_back():
    c = three()
    # Newest first: an old song reported again after the real one.
    c.calibrate([live(1470, at(17, 36)), live(1469, at(17, 32))])
    assert c.offset == timedelta(minutes=2)
    assert c.current_index(at(17, 37)) == 1


def test_picks_last_entry_that_has_started():
    c = three()
    assert c.current_index(at(17, 45)) == 1
    assert c.current_index(at(17, 30)) == 1
    c.offset = timedelta(minutes=20)
    assert c.current_index(at(17, 45)) == 0


def test_nothing_long_before_the_first_song_or_without_schedule():
    assert three().current_index(at(16)) is None
    assert clock().current_index(at(17)) is None


def test_on_air_shortly_before_the_first_song():
    c = clock((2000, at(0, day=25)))
    assert c.current_index(at(23, 29, day=24)) is None
    assert c.current_index(at(23, 31, day=24)) == 0


def test_stays_on_a_song_that_is_still_playing():
    c = clock((3, at(17)), (2, at(17, 3)), (1, at(17, 10)))
    c.calibrate([live(3, at(17), minutes=5)])
    assert c.current_index(at(17, 4)) == 0
    assert c.until(0) == at(17, 5)
    assert c.current_index(at(17, 5)) == 1


def test_nonsense_end_time_cannot_hold_the_position():
    c = three()
    c.calibrate([live(1470, at(17), minutes=600)])
    assert c.current_index(at(17, 31)) == 1


def test_number_one_runs_until_half_an_hour_after_the_end():
    c = clock((1, at(23, 51, day=31)))
    c.offset = timedelta(minutes=1)
    assert c.until(0) == new_year(0, 1)
    assert c.current_index(new_year(0, 30)) == 0
    assert c.current_index(new_year(0, 31)) is None


def test_new_hour_follows_the_offset():
    c = clock((3, at(16, 50)), (2, at(16, 58)), (1, at(17, 5)))
    assert [c.new_hour(i) for i in range(3)] == [None, None, 17]
    c.offset = timedelta(minutes=3)
    assert [c.new_hour(i) for i in range(3)] == [None, 17, None]


def test_edition_and_season():
    assert edition_year(at(12)) == 2026
    assert edition_year(new_year(0, 10)) == 2026
    assert is_broadcast_season(at(23, 45, day=24))
    assert is_broadcast_season(new_year(0, 10))
    assert not is_broadcast_season(at(12, day=23))
    assert not is_broadcast_season(datetime(2027, 1, 2, tzinfo=AMSTERDAM))
