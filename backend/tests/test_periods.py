import datetime as dt

import pytest

from app.core.periods import IST, resolve_period


def ist(year, month, day, hour=0, minute=0, second=0, microsecond=0):
    return dt.datetime(year, month, day, hour, minute, second, microsecond, tzinfo=IST)


def test_today_starts_at_midnight_ist():
    period = resolve_period("today", now=ist(2026, 12, 12, 14, 30))
    assert period.start_ist == ist(2026, 12, 12)
    assert period.end_ist == ist(2026, 12, 12, 14, 30)
    assert period.from_date == dt.date(2026, 12, 12)
    assert period.to_date == dt.date(2026, 12, 12)
    # 00:00 IST == 18:30 UTC previous day
    assert period.start_utc == dt.datetime(2026, 12, 11, 18, 30)


def test_week_starts_on_monday_sunday_boundary():
    period = resolve_period("week", now=ist(2026, 12, 13, 10, 0))
    assert period.start_ist == ist(2026, 12, 7)  # Monday
    assert period.from_date == dt.date(2026, 12, 7)
    assert period.to_date == dt.date(2026, 12, 13)


def test_week_monday_boundary_is_its_own_week():
    period = resolve_period("week", now=ist(2026, 12, 7, 0, 0))
    assert period.start_ist == ist(2026, 12, 7)
    assert period.to_date == dt.date(2026, 12, 7)


def test_month_starts_on_first():
    period = resolve_period("month", now=ist(2026, 12, 12, 9, 15))
    assert period.start_ist == ist(2026, 12, 1)
    assert period.from_date == dt.date(2026, 12, 1)
    assert period.to_date == dt.date(2026, 12, 12)


def test_fy_after_april_first():
    period = resolve_period("fy", now=ist(2026, 4, 1, 0, 0))
    assert period.start_ist == ist(2026, 4, 1)
    assert period.from_date == dt.date(2026, 4, 1)


def test_fy_before_april_first_uses_previous_year():
    period = resolve_period("fy", now=ist(2026, 3, 31, 23, 59))
    assert period.start_ist == ist(2025, 4, 1)
    assert period.from_date == dt.date(2025, 4, 1)
    assert period.to_date == dt.date(2026, 3, 31)


def test_custom_is_inclusive_of_both_dates():
    period = resolve_period("custom", dt.date(2026, 12, 1), dt.date(2026, 12, 12), now=ist(2026, 12, 13))
    assert period.start_ist == ist(2026, 12, 1)
    assert period.end_ist == ist(2026, 12, 12, 23, 59, 59, 999999)
    assert period.start_utc == dt.datetime(2026, 11, 30, 18, 30)
    assert period.label == "01 Dec 2026 – 12 Dec 2026, IST"


def test_custom_requires_dates_and_valid_order():
    with pytest.raises(ValueError):
        resolve_period("custom")
    with pytest.raises(ValueError):
        resolve_period("custom", dt.date(2026, 12, 12), dt.date(2026, 12, 1))


def test_unknown_period_rejected():
    with pytest.raises(ValueError):
        resolve_period("fortnight")


def test_fy_boundary_march_31_to_april_1():
    march = resolve_period("fy", now=ist(2026, 3, 31, 23, 59, 59))
    april = resolve_period("fy", now=ist(2026, 4, 1, 0, 0, 0))

    assert march.from_date == dt.date(2025, 4, 1)
    assert march.to_date == dt.date(2026, 3, 31)
    assert april.from_date == dt.date(2026, 4, 1)
    assert april.to_date == dt.date(2026, 4, 1)
    assert march.start_ist == ist(2025, 4, 1)
    assert april.start_ist == ist(2026, 4, 1)


def test_week_sunday_and_monday_boundaries_are_explicit():
    sunday = resolve_period("week", now=ist(2026, 12, 13, 23, 59))
    monday = resolve_period("week", now=ist(2026, 12, 14, 0, 0))

    # Sunday belongs to the week that started the previous Monday.
    assert sunday.start_ist == ist(2026, 12, 7)
    assert sunday.from_date == dt.date(2026, 12, 7)
    assert sunday.to_date == dt.date(2026, 12, 13)

    # Monday starts a fresh week on the same day.
    assert monday.start_ist == ist(2026, 12, 14)
    assert monday.from_date == dt.date(2026, 12, 14)
    assert monday.to_date == dt.date(2026, 12, 14)


def test_month_start_uses_ist_when_server_clock_is_utc():
    # 30 Nov 2026 20:00 UTC is already 1 Dec 2026 01:30 IST.
    utc_now = dt.datetime(2026, 11, 30, 20, 0, tzinfo=dt.timezone.utc)
    period = resolve_period("month", now=utc_now)

    assert period.start_ist == ist(2026, 12, 1)
    assert period.from_date == dt.date(2026, 12, 1)
    assert period.to_date == dt.date(2026, 12, 1)
    assert period.start_utc == dt.datetime(2026, 11, 30, 18, 30)
