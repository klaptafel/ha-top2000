from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from chart_parser import parse_chart_list  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "top2k_lijst_sample.html"


def _parse():
    return parse_chart_list(FIXTURE.read_text(encoding="utf-8"))


def test_single_artist_entry():
    entries = _parse()
    e = entries[1]
    assert e.title == "Bohemian Rhapsody"
    assert e.artist == "Queen"
    assert e.year == 1975
    assert e.song_id == 3254


def test_multi_artist_entry_joined_with_comma():
    entries = _parse()
    e = entries[1881]
    assert e.title == "Don't You Worry Child"
    assert e.artist == "John Martin, Swedish House Mafia"
    assert e.year == 2012


def test_five_artist_entry():
    entries = _parse()
    e = entries[1980]
    assert e.artist == "Coldplay, Little Simz, Burna Boy, Elyanna, TINI"


def test_html_entities_are_unescaped():
    entries = _parse()
    e = entries[1912]
    assert e.artist == "Suzan & Freek, Claude"


def test_boundary_positions_present():
    entries = _parse()
    assert entries[2000].title == "Touch Me"
    assert entries[2000].artist == "The Doors"
    assert entries[2000].year == 1969


def test_unknown_position_is_absent():
    entries = _parse()
    assert 999 not in entries
