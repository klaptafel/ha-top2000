"""Pure HTML-parsing for top2k.nl's full Top 2000 list, with no Home Assistant
dependency, so it's directly testable without an HA install (homeassistant
isn't installable in this dev environment, confirmed). chart_list.py wraps
this with the actual HTTP fetch + in-memory cache."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

# Matches one <li value="POSITION">...</li> entry of top2k.nl/lijst's
# <ol class="ssr-list">. Confirmed live (2026-12-25): the whole list is
# plain server-rendered HTML, no client-side JS needed to read it, exactly
# 2000 entries in order. A song can have several <a href="/artist/..">
# links (collaborations), joined here with ", ".
_ROW_RE = re.compile(r'<li value="(\d+)">(.*?)</li>', re.DOTALL)
_SONG_RE = re.compile(r'<a href="/song/(\d+)">(.*?)</a>')
_ARTIST_RE = re.compile(r'<a href="/artist/\d+">(.*?)</a>')
_YEAR_RE = re.compile(r"\((\d{4})\)\s*$")


@dataclass
class ChartEntry:
    position: int
    song_id: int
    title: str
    artist: str
    year: int | None


def parse_chart_list(html_body: str) -> dict[int, ChartEntry]:
    """song_id is this list's only purpose beyond a basic title/artist/year
    fallback: it's the key needed to look up a song's full ranking history
    via top2k.nl's own /api/song/{id} (see song_detail.py), which this list
    page itself never exposes."""
    entries: dict[int, ChartEntry] = {}
    for match in _ROW_RE.finditer(html_body):
        position = int(match.group(1))
        row = match.group(2)
        song_match = _SONG_RE.search(row)
        if not song_match:
            continue
        artists = _ARTIST_RE.findall(row)
        year_match = _YEAR_RE.search(html.unescape(row))
        entries[position] = ChartEntry(
            position=position,
            song_id=int(song_match.group(1)),
            title=html.unescape(song_match.group(2)),
            artist=", ".join(html.unescape(a) for a in artists),
            year=int(year_match.group(1)) if year_match else None,
        )
    return entries
