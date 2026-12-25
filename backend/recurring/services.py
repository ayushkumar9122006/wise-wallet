from datetime import date, timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from django.db import transaction

from core.money import ZERO, money
from hubModels.models import RecurringTransaction, Transaction, Wallet

F = RecurringTransaction.Frequency
STEP = {
    F.DAILY: relativedelta(days=1), F.WEEKLY: relativedelta(weeks=1), F.MONTHLY: relativedelta(months=1),
    F.QUARTERLY: relativedelta(months=3), F.YEARLY: relativedelta(years=1),
}
APPROX_DAYS = {F.DAILY: 1, F.WEEKLY: 7, F.MONTHLY: 31, F.QUARTERLY: 92, F.YEARLY: 366}
PER_YEAR = {F.DAILY: 365, F.WEEKLY: 52, F.MONTHLY: 12, F.QUARTERLY: 4, F.YEARLY: 1}


def occurrence(schedule, n: int) -> date:
    """
    The n-th date, counted from the start. Stepping from the previous date instead
    would turn the 31st into the 28th for good after one February.
    """
    return schedule.start_date + STEP[schedule.frequency] * (schedule.interval * n)


def next_on_or_after(schedule, day: date) -> date | None:
    """The first occurrence from ``day`` on, or None if the schedule has ended by then."""
    n = max((day - schedule.start_date).days // (APPROX_DAYS[schedule.frequency] * schedule.interval), 0)
    while (when := occurrence(schedule, n)) < day:
        n += 1
    return None if schedule.end_date and when > schedule.end_date else when


def reschedule(schedule, today: date) -> None:
    """Point a new, edited or resumed schedule at its next date. Past dates are not created."""
    posted_today = schedule.occurrences.filter(date=today).exists()
    schedule.next_date = next_on_or_after(schedule, today + timedelta(days=1) if posted_today else today)
    schedule.save(update_fields=['next_date'])


def occurrences_between(schedule, start: date, end: date) -> list[date]:
    dates, when = [], next_on_or_after(schedule, start)
    while when and when <= end:
        dates.append(when)
        when = next_on_or_after(schedule, when + timedelta(days=1))
    return dates


def monthly_cost(schedule) -> Decimal:
    return money(schedule.value * PER_YEAR[schedule.frequency] / 12 / schedule.interval)


def post_due(wallet: Wallet, today: date) -> int:
    """
    Create every occurrence due up to today. Safe to run at any time, repeatedly
    or concurrently: the row lock serialises workers, and the unique constraint on
    (recurring, date) holds even where the database has no row locks.
    """
    created = 0
    due = wallet.recurring.filter(is_active=True, next_date__lte=today).values_list('pk', flat=True)
    for pk in list(due):
        with transaction.atomic():
            schedule = (RecurringTransaction.objects.select_for_update()
                        .filter(pk=pk, is_active=True, next_date__lte=today).first())
            if schedule is None:
                continue
            dates = occurrences_between(schedule, schedule.next_date, today)
            already = set(schedule.occurrences.filter(date__in=dates).values_list('date', flat=True))
            missing = [d for d in dates if d not in already]
            Transaction.objects.bulk_create([
                Transaction(
                    wallet=wallet, recurring=schedule, date=when, title=schedule.title, type=schedule.type,
                    value=schedule.value, account_id=schedule.account_id,
                    transfer_account_id=schedule.transfer_account_id, label_id=schedule.label_id,
                    payment_method=schedule.payment_method, notes=schedule.notes, update_wallet=True,
                ) for when in missing
            ], ignore_conflicts=True)
            schedule.next_date = next_on_or_after(schedule, today + timedelta(days=1))
            schedule.save(update_fields=['next_date'])
            created += len(missing)
    return created


def upcoming(wallet: Wallet, today: date, days: int = 30) -> list[dict]:
    end = today + timedelta(days=days)
    schedules = (wallet.recurring.filter(is_active=True, next_date__lte=end)
                 .select_related('label', 'account', 'transfer_account'))
    items = [
        {'recurring_id': s.pk, 'title': s.title, 'type': s.type, 'amount': s.value, 'date': when,
         'days_left': (when - today).days, 'color': s.label.color if s.label else None}
        for s in schedules for when in occurrences_between(s, max(s.next_date, today), end)
    ]
    return sorted(items, key=lambda i: (i['date'], i['title']))


def commitments(wallet: Wallet) -> dict:
    """What active schedules add up to in an average month."""
    result = {'EXPENSE': ZERO, 'EARNING': ZERO}
    for schedule in wallet.recurring.filter(is_active=True, next_date__isnull=False).exclude(type='TRANSFER'):
        result[schedule.type] += monthly_cost(schedule)
    return {'monthly_expense': result['EXPENSE'], 'monthly_income': result['EARNING']}
