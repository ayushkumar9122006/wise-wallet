from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from django.db.models import Sum

from core import ledger
from core.money import ZERO, money, percent
from core.periods import Period, month_of, week_of
from hubModels.models import Transaction, Wallet

from .models import Budget

THRESHOLDS = (100, 90, 70)


@dataclass(frozen=True)
class Status:
    budget: Budget
    period: Period
    spent: Decimal
    carried: Decimal
    today: date

    @property
    def limit(self) -> Decimal:
        return self.budget.amount + self.carried

    @property
    def remaining(self) -> Decimal:
        return self.limit - self.spent

    @property
    def percent(self) -> Decimal:
        return percent(self.spent, self.limit)

    @property
    def threshold(self) -> int:
        """The highest alert level reached, or 0."""
        return next((t for t in THRESHOLDS if self.spent * 100 >= self.limit * t), 0)

    @property
    def state(self) -> str:
        if self.today < self.period.start:
            return 'UPCOMING'
        if self.today > self.period.end:
            return 'ENDED'
        # Exactly 100% is used up, not overspent
        if self.spent > self.limit:
            return 'EXCEEDED'
        return {100: 'CRITICAL', 90: 'CRITICAL', 70: 'WARNING', 0: 'OK'}[self.threshold]

    def as_dict(self) -> dict:
        days_left = max((self.period.end - self.today).days + 1, 0) if self.today >= self.period.start else self.period.days
        return {
            'period_start': self.period.start, 'period_end': self.period.end, 'days_left': days_left,
            'limit': str(self.limit), 'carried_over': str(self.carried), 'spent': str(self.spent),
            'remaining': str(self.remaining), 'percent': str(self.percent), 'state': self.state,
            'per_day_left': str(money(self.remaining / days_left)) if days_left and self.remaining > 0 else '0.00',
        }


def current_period(budget: Budget, today: date) -> Period:
    if budget.period == Budget.Period.CUSTOM:
        return Period(budget.start_date, budget.end_date)
    # Before a budget starts, show the first period it will cover
    day = max(today, budget.start_date)
    if budget.end_date:
        day = min(day, budget.end_date)
    return (week_of if budget.period == Budget.Period.WEEKLY else month_of)(day)


def statuses(wallet: Wallet, today: date, budgets=None) -> list[Status]:
    """Status of every active budget, using one query for all spending however many budgets there are."""
    if budgets is None:
        budgets = wallet.budgets.filter(is_active=True).select_related('category')
    budgets = list(budgets)
    if not budgets:
        return []
    periods = {b.pk: current_period(b, today) for b in budgets}
    earliest = min(_first_period(b).start if b.rollover else periods[b.pk].start for b in budgets)
    latest = max(p.end for p in periods.values())
    spending = _daily_spending(wallet, earliest, latest)

    result = []
    for budget in budgets:
        days = spending[budget.category_id]
        period = periods[budget.pk]
        result.append(Status(budget, period, _spent(days, period), _carried(budget, days, period), today))
    return result


def _first_period(budget: Budget) -> Period:
    return current_period(budget, budget.start_date)


def _daily_spending(wallet, start, end) -> dict:
    """``{category id: {date: amount}}``; None is all spending, and parents include their children."""
    rows = (Transaction.objects.filter(wallet=wallet, type='EXPENSE').between(start, end).order_by()
            .values('date', 'label_id', 'label__parent_id').annotate(total=Sum(ledger.SIGNED)))
    spending = defaultdict(lambda: defaultdict(lambda: ZERO))
    for row in rows:
        for category in {None, row['label_id'], row['label__parent_id']}:
            spending[category][row['date']] += money(row['total'])
    return spending


def _spent(days: dict, period: Period) -> Decimal:
    return sum((amount for day, amount in days.items() if day in period), ZERO)


def _carried(budget: Budget, days: dict, current: Period) -> Decimal:
    """Unspent money accumulates. Overspending does not become a debt on the next period."""
    if not budget.rollover or budget.period == Budget.Period.CUSTOM:
        return ZERO
    by_period = defaultdict(lambda: ZERO)
    period_of = week_of if budget.period == Budget.Period.WEEKLY else month_of
    for day, amount in days.items():
        by_period[period_of(day).start] += amount
    carried, period = ZERO, _first_period(budget)
    while period.start < current.start:
        carried = max(budget.amount + carried - by_period[period.start], ZERO)
        period = period_of(period.end + timedelta(days=1))
    return carried


def round_up(amount: Decimal) -> Decimal:
    """To two significant digits: 1,234 becomes 1,300."""
    if amount <= 0:
        return ZERO
    step = Decimal(10) ** max(amount.adjusted() - 1, 0)
    return money((amount / step).to_integral_value(ROUND_CEILING) * step)


def recommendations(wallet: Wallet, today: date) -> dict:
    """Monthly budgets suggested from what was actually spent in the last complete months."""
    from analytics.services import complete_months
    months = complete_months(wallet, today, 3)
    if len(months) < 2:
        return {'months': len(months), 'items': []}
    existing = {b.category_id: b for b in wallet.budgets.filter(is_active=True, period=Budget.Period.MONTHLY)}
    items = []
    for category in ledger.spending_by_category(wallet.transactions.between(months[0].start, months[-1].end)):
        if category['category_id'] is None or category['total'] <= 0:
            continue
        average = money(category['total'] / len(months))
        suggested = round_up(average)
        budget = existing.get(category['category_id'])
        if budget is None:
            reason = 'NEW'
        elif average > budget.amount:
            reason = 'RAISE_OR_CUT'
        elif average < budget.amount * Decimal('0.6'):
            reason = 'LOWER'
        else:
            continue
        items.append({
            'category_id': category['category_id'], 'category_name': category['name'], 'color': category['color'],
            'average': average, 'suggested': suggested, 'reason': reason,
            'budget_id': budget.pk if budget else None, 'current_amount': budget.amount if budget else None,
        })
    return {'months': len(months), 'items': items[:8]}
