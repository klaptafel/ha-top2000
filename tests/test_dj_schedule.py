from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from dj_schedule import AMSTERDAM, block_at, merge, parse_broadcasts, roster  # noqa: E402


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=AMSTERDAM)


def row(title, presenters, start, stop):
    return {"title": title, "presenters": presenters, "startdatetime": start, "stopdatetime": stop}


FEED = {
    "data": [
        row("NPO Radio 2 Top 2000", "Invaller", "2026-12-27T14:00:00", "2026-12-27T17:00:00"),
        row("Een ander programma", "Iemand", "2026-12-27T17:00:00", "2026-12-27T18:00:00"),
        row("NPO Radio 2 Top 2000", None, "2026-12-27T18:00:00", "2026-12-27T20:00:00"),
        {"title": "NPO Radio 2 Top 2000"},
    ]
}


def test_roster_covers_the_whole_edition():
    blocks = roster(2026)
    assert len(blocks) == 7 * 12
    assert blocks[0].start == at(25, 0)
    assert blocks[-1].end == datetime(2027, 1, 1, tzinfo=AMSTERDAM)
    assert roster(2027) == []


def test_only_complete_top_2000_rows():
    assert [b.presenter for b in parse_broadcasts(FEED)] == ["Invaller"]
    assert parse_broadcasts({}) == []


def test_feed_wins_and_roster_fills_the_rest():
    blocks = merge(roster(2026), parse_broadcasts(FEED))
    assert block_at(blocks, at(27, 13, 59)).presenter == "Annemieke Schollaardt"
    assert block_at(blocks, at(27, 14)).presenter == "Invaller"
    after = block_at(blocks, at(27, 17))
    assert (after.presenter, after.start) == ("Ruud de Wild", at(27, 17))
    assert block_at(blocks, datetime(2027, 1, 1, tzinfo=AMSTERDAM)) is None
