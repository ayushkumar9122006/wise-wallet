"""
Decides what is worth telling the user, once. Every event has a ``dedupe_key``
with a unique constraint, so running this repeatedly is harmless.
"""
import logging
from datetime import timedelta

from django.core.mail import send_mail
from django.utils import timezone

from analytics.services import unusual_transactions
from budgets import services as budget_services
from core import ledger
from core.money import format_money
from core.periods import month_of, user_today
from recurring.services import post_due
from savings import services as savings_services

from .models import Notification

logger = logging.getLogger(__name__)
Kind, Level = Notification.Kind, Notification.Level
GOAL_MILESTONES = (100, 75, 50, 25)


def process_user(user) -> dict:
    """Post due schedules, then announce anything new."""
    wallet, today = user.get_wallet(), user_today(user)
    posted = post_due(wallet, today)
    pending = [
        *_budgets(user, wallet, today), *_goals(user, wallet, today), *_reminders(user, wallet, today),
        *_unusual(user, wallet, today), *_monthly_summary(user, wallet, today),
    ]
    known = set(user.notifications.filter(dedupe_key__in=[n.dedupe_key for n in pending])
                .values_list('dedupe_key', flat=True))
    new = [n for n in pending if n.dedupe_key not in known]
    Notification.objects.bulk_create(new, ignore_conflicts=True)
    return {'posted': posted, 'notified': len(new)}


def _highest_only(user, prefix: str, levels: tuple, reached: int) -> bool:
    """
    True if ``reached`` is news. Jumping from 60% to 105% gives one alert, not
    three, and falling back from 95% to 75% gives none.
    """
    higher = [f'{prefix}:{level}' for level in levels if level >= reached]
    return not user.notifications.filter(dedupe_key__in=higher).exists()


def _budgets(user, wallet, today):
    for status in budget_services.statuses(wallet, today):
        reached = status.threshold
        prefix = f'budget:{status.budget.pk}:{status.period.start}'
        if status.state in ('UPCOMING', 'ENDED') or not reached:
            continue
        if not _highest_only(user, prefix, budget_services.THRESHOLDS, reached):
            continue
        spent, limit = (format_money(v, user.currency) for v in (status.spent, status.limit))
        title = (f'{status.budget.name} is over budget' if status.state == 'EXCEEDED'
                 else f'{status.budget.name}: {status.percent:.0f}% used')
        yield Notification(
            user=user, kind=Kind.BUDGET, level=Level.CRITICAL if reached == 100 else Level.WARNING,
            title=title, body=f'You have spent {spent} of {limit}. The period ends on {status.period.end:%d %B}.',
            link='/budgets', dedupe_key=f'{prefix}:{reached}')


def _goals(user, wallet, today):
    for goal in savings_services.statuses(wallet.saving_plans.filter(active=True), today):
        # Compared as amounts: 99.96% rounds to 100 but is not there yet
        reached = next((m for m in GOAL_MILESTONES if goal.saved * 100 >= goal.plan.amount * m), 0)
        if not reached or not _highest_only(user, f'goal:{goal.plan.pk}', GOAL_MILESTONES, reached):
            continue
        saved = format_money(goal.saved, user.currency)
        yield Notification(
            user=user, kind=Kind.GOAL, level=Level.SUCCESS,
            title=f'Goal reached: {goal.plan.title}' if reached == 100 else f'{goal.plan.title} is {reached}% funded',
            body=f'You have saved {saved} of {format_money(goal.plan.amount, user.currency)}.',
            link='/goals', dedupe_key=f'goal:{goal.plan.pk}:{reached}')


def _reminders(user, wallet, today):
    for schedule in wallet.recurring.filter(is_active=True, next_date__gt=today, remind_days_before__gt=0):
        days = (schedule.next_date - today).days
        if days <= schedule.remind_days_before:
            yield Notification(
                user=user, kind=Kind.RECURRING, title=f'{schedule.title} is due {"tomorrow" if days == 1 else f"in {days} days"}',
                body=f'{format_money(schedule.value, user.currency)} on {schedule.next_date:%d %B}.',
                link='/recurring', dedupe_key=f'recurring:{schedule.pk}:{schedule.next_date}')


def _unusual(user, wallet, today):
    for item in unusual_transactions(wallet, today, days=7):
        yield Notification(
            user=user, kind=Kind.UNUSUAL, level=Level.WARNING, title=f'Unusually large: {item["title"]}'[:140],
            body=f'{format_money(item["amount"], user.currency)} is {item["times_typical"]} times your typical '
                 f'{item["category"]} expense ({format_money(item["typical"], user.currency)}).',
            link='/analytics', dedupe_key=f'unusual:{item["transaction_id"]}')


def _monthly_summary(user, wallet, today):
    month = month_of(month_of(today).start - timedelta(days=1))
    rows = wallet.transactions.between(month.start, month.end)
    if not rows.exists():
        return
    totals = ledger.totals(rows)
    income, expense, net = (format_money(v, user.currency) for v in (totals.income, totals.expense, totals.net))
    yield Notification(
        user=user, kind=Kind.SUMMARY, title=f'Your {month.start:%B} summary',
        body=f'Income {income}, spending {expense}, net {net}.', link=f'/reports?date={month.start}',
        dedupe_key=f'summary:{month.start:%Y-%m}')


def send_email_digest(user) -> int:
    """One message with everything new, if the user asked for email. Failures are retried on the next run."""
    if not user.email_notifications:
        return 0
    recent = timezone.now() - timedelta(days=2)  # Never a backlog when email is first switched on
    pending = list(user.notifications.filter(emailed_at=None, read_at=None, created_at__gte=recent)[:20])
    if not pending:
        return 0
    text = '\n\n'.join(f'{n.title}\n{n.body}' for n in pending)
    text += '\n\nYou can turn these emails off in WiseWallet under Settings.'
    subject = pending[0].title if len(pending) == 1 else f'{len(pending)} updates from WiseWallet'
    send_mail(subject, text, None, [user.email])
    Notification.objects.filter(pk__in=[n.pk for n in pending]).update(emailed_at=timezone.now())
    return len(pending)
