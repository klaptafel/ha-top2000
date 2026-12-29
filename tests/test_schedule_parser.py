from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from schedule_parser import clean_title, parse_schedule  # noqa: E402

# Shape confirmed live against
# https://www.nporadio2.nl/api/charts/npo-radio-2-top-2000-van-2026-12-25,
# fetched 2026-12-26 (trimmed to the fields parse_schedule actually reads).
SAMPLE_PAYLOAD = {
    "chartDate": "2026-12-25",
    "slug": "npo-radio-2-top-2000-van-2026-12-25",
    "positions": [
        {
            "broadcastUnixTime": 1798305906000,
            "position": {"current": 1459, "label": "-127", "previous": 1332, "type": "fallen"},
            "track": {
                "artist": "Eros Ramazzotti & Tina Turner",
                "title": "Cose Della Vita",
                "coverUrl": "https://npo-artistdb.b-cdn.net/images/abc.jpg",
            },
        },
        {
            "broadcastUnixTime": 1798306200000,
            "position": {"current": 1458, "label": "Nieuw", "previous": 0, "type": "new"},
            "track": {"artist": "HUNTR/X", "title": "Golden", "coverUrl": None},
        },
    ],
}


def test_parses_position_title_artist_cover():
    entries = parse_schedule(SAMPLE_PAYLOAD)
    e = entries[1459]
    assert e.title == "Cose Della Vita"
    assert e.artist == "Eros Ramazzotti & Tina Turner"
    assert e.cover_url == "https://npo-artistdb.b-cdn.net/images/abc.jpg"


def test_broadcast_unix_time_is_milliseconds():
    entries = parse_schedule(SAMPLE_PAYLOAD)
    assert entries[1459].broadcast_at.isoformat() == "2026-12-26T17:25:06+00:00"


def test_missing_cover_url_is_none():
    entries = parse_schedule(SAMPLE_PAYLOAD)
    assert entries[1458].cover_url is None


def test_entry_missing_track_title_is_skipped():
    entries = parse_schedule(
        {"positions": [{"broadcastUnixTime": 1, "position": {"current": 1}, "track": {"artist": "X"}}]}
    )
    assert entries == {}


def test_no_positions_key_returns_empty():
    assert parse_schedule({}) == {}


def test_drops_the_album_version_label_only():
    assert clean_title("Child In Time (Albumversie)") == "Child In Time"
    assert clean_title("Tubular Bells (Part 1 Albumversie)") == "Tubular Bells (Part 1)"
    assert clean_title("Aan De Kust (Live)") == "Aan De Kust (Live)"
