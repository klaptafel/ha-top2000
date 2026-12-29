"""Who presents when, with no Home Assistant dependency, so it's directly
testable without an HA install (see tests/test_dj_schedule.py). djs.py wraps
this with the actual HTTP fetch."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

AMSTERDAM = ZoneInfo("Europe/Amsterdam")

# The announced roster: starting hour and presenter, the same every day. Only
# fills in what NPO's feed doesn't carry, which is roughly the running day.
_ROSTERS: dict[int, list[tuple[int, str]]] = {
    2026: [
        (0, "Tim Op het Broek"),
        (2, "Tannaz Hajeby"),
        (4, "Klaas van Kruistum"),
        (6, "Jorien Renkema"),
        (8, "Daniel Lippens & Roelof de Vries"),
        (10, "Bart Arens"),
        (12, "Annemieke Schollaardt"),
        (14, "Paul Rabbering"),
        (16, "Ruud de Wild"),
        (18, "Jeroen van Inkel"),
        (20, "Emmely de Wilt"),
        (22, "Morad El Ouakili"),
    ]
}


@dataclass(frozen=True)
class DJBlock:
    start: datetime
    end: datetime
    presenter: str


def roster(year: int) -> list[DJBlock]:
    """Empty for a year without a known roster."""
    slots = _ROSTERS.get(year, [])
    blocks = []
    for day in range(25, 32) if slots else ():
        midnight = datetime(year, 12, day, tzinfo=AMSTERDAM)
        for i, (hour, presenter) in enumerate(slots):
            end = slots[i + 1][0] if i + 1 < len(slots) else 24
            blocks.append(DJBlock(midnight + timedelta(hours=hour), midnight + timedelta(hours=end), presenter))
    return blocks


def merge(fixed: list[DJBlock], feed: list[DJBlock]) -> list[DJBlock]:
    """The feed wins, the roster keeps the parts before and after it."""
    for block in feed:
        parts = []
        for old in fixed:
            parts.append(replace(old, end=min(old.end, block.start)))
            parts.append(replace(old, start=max(old.start, block.end)))
        fixed = [part for part in parts if part.start < part.end]
    return sorted(fixed + feed, key=lambda block: block.start)


def block_at(blocks: list[DJBlock], moment: datetime) -> DJBlock | None:
    return next((block for block in blocks if block.start <= moment < block.end), None)


def parse_broadcasts(payload: dict) -> list[DJBlock]:
    """Only Top 2000 blocks: the feed carries regular shows too."""
    blocks = []
    for raw in payload.get("data") or []:
        try:
            start = datetime.fromisoformat(raw["startdatetime"]).replace(tzinfo=AMSTERDAM)
            end = datetime.fromisoformat(raw["stopdatetime"]).replace(tzinfo=AMSTERDAM)
            presenter = raw["presenters"]
            if "Top 2000" in raw["title"] and presenter and start < end:
                blocks.append(DJBlock(start, end, presenter))
        except (KeyError, TypeError, ValueError):
            # Undocumented feed: skip a malformed row, keep the rest.
            continue
    return sorted(blocks, key=lambda block: block.start)
