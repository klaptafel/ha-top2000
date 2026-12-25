from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from song_parser import parse_song_detail  # noqa: E402

# Real response from https://www.top2k.nl/api/song/4747, fetched 2026-12-25.
STARBOY_PAYLOAD = {
    "data_id": 4747,
    "name": "Starboy",
    "song_id": 4747,
    "song_name": "Starboy",
    "year": 2016,
    "rank": 1884,
    "rankings": {"2022": 1386, "2023": 1369, "2024": 1692, "2025": 1738, "2026": 1884},
    "genre": "Soul & R&B",
    "cover_url": "https://i.scdn.co/image/ab67616d00001e02a048415db06a5b6fa7ec4e1a",
    "cover_album": {
        "name": "Starboy",
        "type": "album",
        "url": "https://open.spotify.com/album/4AdZV63ycxFLF6Hcol0QnB",
    },
    "artists": [
        {"artist_id": 1352, "artist_name": "Daft Punk"},
        {"artist_id": 1888, "artist_name": "The Weeknd"},
    ],
}


def test_parses_title_artist_year():
    detail = parse_song_detail(STARBOY_PAYLOAD)
    assert detail.song_id == 4747
    assert detail.title == "Starboy"
    assert detail.artist == "Daft Punk, The Weeknd"
    assert detail.year == 2016


def test_cover_url_is_the_image_not_the_spotify_album_page():
    detail = parse_song_detail(STARBOY_PAYLOAD)
    assert detail.cover_url == "https://i.scdn.co/image/ab67616d00001e02a048415db06a5b6fa7ec4e1a"


def test_rankings_keyed_by_int_year():
    detail = parse_song_detail(STARBOY_PAYLOAD)
    assert detail.rankings == {2022: 1386, 2023: 1369, 2024: 1692, 2025: 1738, 2026: 1884}


def test_missing_optional_fields_dont_error():
    detail = parse_song_detail({"song_id": 1, "song_name": "X", "year": 2000})
    assert detail.artist == ""
    assert detail.genre is None
    assert detail.cover_url is None
    assert detail.rankings == {}
