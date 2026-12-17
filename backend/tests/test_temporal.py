from app.services.temporal import periods
import pytest


def test_winter_crosses_year_and_preserves_partial_windows():
    assert list(periods("2025-12-15", "2026-03-04", "seasonal")) == [
        ("2026-winter", "2025-12-15", "2026-02-28"),
        ("2026-summer", "2026-03-01", "2026-03-04")]


def test_leap_month():
    assert list(periods("2024-02-01", "2024-03-01", "monthly"))[0][2] == "2024-02-29"


def test_invalid_period():
    with pytest.raises(ValueError):
        list(periods("2026-01-01", "2025-01-01", "monthly"))
