from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "top2000"))

from trend import compute_trend  # noqa: E402


def test_riser():
    trend, delta = compute_trend(position=1200, rankings={2025: 1500, 2026: 1200}, current_year=2026)
    assert trend == "stijger"
    assert delta == 300


def test_faller():
    trend, delta = compute_trend(position=1500, rankings={2025: 1200, 2026: 1500}, current_year=2026)
    assert trend == "daler"
    assert delta == -300


def test_unchanged():
    trend, delta = compute_trend(position=1200, rankings={2025: 1200, 2026: 1200}, current_year=2026)
    assert trend == "gelijk"
    assert delta == 0


def test_no_last_year_but_charted_before_means_returning():
    trend, delta = compute_trend(position=1200, rankings={2022: 1800, 2026: 1200}, current_year=2026)
    assert trend == "terug"
    assert delta is None


def test_no_prior_years_at_all_means_new():
    trend, delta = compute_trend(position=1200, rankings={2026: 1200}, current_year=2026)
    assert trend == "nieuw"
    assert delta is None
