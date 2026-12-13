"""Indian Standard Time periods and date-range resolution.

All boundaries are computed in Asia/Kolkata (UTC+05:30). India does not observe
DST, so a fixed offset is used instead of relying on the system tz database.

Database timestamps in this project are stored as naive UTC values (SQLite
`CURRENT_TIMESTAMP`, and `crud._utcnow()`). `PeriodRange.start_utc`/`end_utc`
expose naive UTC datetimes ready for comparisons, while `start_ist`/`end_ist`
are timezone-aware for display and tests.
"""

import datetime as dt
from dataclasses import dataclass
from typing import Optional

IST = dt.timezone(dt.timedelta(hours=5, minutes=30), name="IST")
VALID_PERIODS = ("today", "week", "month", "fy", "custom")

DATE_FMT = "%d %b %Y"


def ist_now(now: Optional[dt.datetime] = None) -> dt.datetime:
    """Return `now` as an aware IST datetime (defaults to the real current time)."""
    if now is None:
        now = dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    return now.astimezone(IST)


def _start_of_day(value: dt.datetime) -> dt.datetime:
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


def _to_utc_naive(value: dt.datetime) -> dt.datetime:
    return value.astimezone(dt.timezone.utc).replace(tzinfo=None)


@dataclass(frozen=True)
class PeriodRange:
    period: str
    start_ist: dt.datetime
    end_ist: dt.datetime
    from_date: dt.date
    to_date: dt.date

    @property
    def start_utc(self) -> dt.datetime:
        return _to_utc_naive(self.start_ist)

    @property
    def end_utc(self) -> dt.datetime:
        return _to_utc_naive(self.end_ist)

    @property
    def label(self) -> str:
        if self.from_date == self.to_date:
            return f"{self.from_date.strftime(DATE_FMT)}, IST"
        return f"{self.from_date.strftime(DATE_FMT)} – {self.to_date.strftime(DATE_FMT)}, IST"


def resolve_period(
    period: Optional[str],
    from_date: Optional[dt.date] = None,
    to_date: Optional[dt.date] = None,
    now: Optional[dt.datetime] = None,
) -> PeriodRange:
    """Resolve a named period (or custom range) into IST boundaries.

    Weeks start on Monday. The Indian financial year starts on 1 April; before
    1 April the FY began in the previous calendar year.
    """
    key = (period or "month").strip().lower()
    current = ist_now(now)

    if key == "custom":
        if from_date is None or to_date is None:
            raise ValueError("Custom period requires both 'from' and 'to' dates")
        if from_date > to_date:
            raise ValueError("'from' date cannot be after 'to' date")
        start = dt.datetime.combine(from_date, dt.time.min, tzinfo=IST)
        end = dt.datetime.combine(to_date, dt.time.max, tzinfo=IST)
        return PeriodRange(key, start, end, from_date, to_date)

    if key == "today":
        start = _start_of_day(current)
    elif key == "week":
        start = _start_of_day(current - dt.timedelta(days=current.weekday()))
    elif key == "month":
        start = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif key == "fy":
        fy_start_year = current.year if current.month >= 4 else current.year - 1
        start = dt.datetime(fy_start_year, 4, 1, tzinfo=IST)
    else:
        raise ValueError(f"Unknown period '{period}'. Expected one of {', '.join(VALID_PERIODS)}")

    return PeriodRange(key, start, current, start.date(), current.date())


def db_utc(value: dt.datetime, db) -> dt.datetime:
    """Adapt a naive UTC datetime for the active database dialect.

    PostgreSQL timestamptz columns compare correctly with aware UTC values.
    SQLite stores naive text timestamps, so it must keep naive values.
    """
    dialect = getattr(getattr(db, "bind", None), "dialect", None)
    if dialect is not None and dialect.name == "postgresql":
        return value.replace(tzinfo=dt.timezone.utc)
    return value
