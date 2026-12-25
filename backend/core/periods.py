"""Date ranges. "Today" is always the user's today, not the server's."""
from dataclasses import dataclass
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta
from django.utils import timezone


def user_today(user) -> date:
    return timezone.now().astimezone(ZoneInfo(user.timezone)).date()


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # inclusive

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def __contains__(self, day: date) -> bool:
        return self.start <= day <= self.end


def week_of(day: date) -> Period:
    start = day - timedelta(days=day.weekday())
    return Period(start, start + timedelta(days=6))


def month_of(day: date) -> Period:
    start = day.replace(day=1)
    return Period(start, start + relativedelta(months=1, days=-1))


def quarter_of(day: date) -> Period:
    start = date(day.year, (day.month - 1) // 3 * 3 + 1, 1)
    return Period(start, start + relativedelta(months=3, days=-1))


def year_of(day: date) -> Period:
    return Period(date(day.year, 1, 1), date(day.year, 12, 31))


CALENDAR = {'week': week_of, 'month': month_of, 'quarter': quarter_of, 'year': year_of}


def previous(period: Period, name: str) -> Period:
    """The calendar period before, or the same number of days before for custom ranges."""
    day_before = period.start - timedelta(days=1)
    if name in CALENDAR:
        return CALENDAR[name](day_before)
    return Period(day_before - timedelta(days=period.days - 1), day_before)


def comparable_previous(period: Period, name: str, today: date) -> Period:
    """
    Like :func:`previous`, but cut to the same number of elapsed days while the
    period is still in progress. Ten days of March against all of February would
    always look like a saving.
    """
    before = previous(period, name)
    if today in period and today < period.end:
        elapsed = (today - period.start).days
        return Period(before.start, min(before.start + timedelta(days=elapsed), before.end))
    return before


def months_back(day: date, count: int) -> list[Period]:
    """The ``count`` complete months before the month containing ``day``, oldest first."""
    first = day.replace(day=1)
    return [month_of(first - relativedelta(months=n)) for n in range(count, 0, -1)]
