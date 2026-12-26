from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from dateutil.relativedelta import relativedelta
from django.db.models import Min, Q, Sum

from core import ledger
from core.money import ZERO, money, percent
from hubModels.models import SavingPlan, Wallet

PACE_DAYS = 90


@dataclass(frozen=True)
class GoalStatus:
    plan: SavingPlan
    saved: Decimal
    pace: Decimal | None  # Actual monthly average, once there is enough history
    today: date

    @property
    def remaining(self) -> Decimal:
        return max(self.plan.amount - self.saved, ZERO)

    @property
    def completed(self) -> bool:
        return self.saved >= self.plan.amount

    @property
    def percent(self) -> Decimal:
        return percent(self.saved, self.plan.amount)

    def estimate(self) -> tuple[date | None, str | None]:
        """When the goal will be reached, and whether that is based on real deposits or on the plan."""
        if self.completed:
            return None, None
        for rate, basis in ((self.pace, 'ACTUAL'), (self.plan.monthly_contribution, 'PLANNED')):
            if rate and rate > 0:
                months = int((self.remaining / rate).to_integral_value(ROUND_CEILING))
                if months <= 1200:
                    return self.today + relativedelta(months=months), basis
        return None, None

    def required_monthly(self) -> Decimal | None:
        """What it takes from now to meet the target date."""
        target = self.plan.goal_date
        if self.completed or not target or target <= self.today:
            return None
        months = max(Decimal((target - self.today).days) / Decimal('30.44'), Decimal(1))
        return (self.remaining / months).quantize(Decimal('0.01'), rounding=ROUND_CEILING)

    def as_dict(self) -> dict:
        when, basis = self.estimate()
        target = self.plan.goal_date
        required = self.required_monthly()
        return {
            'saved': str(self.saved), 'remaining': str(self.remaining),
            'percent': str(self.percent if self.percent is not None else ZERO),
            'completed': self.completed, 'estimated_date': when, 'estimate_basis': basis,
            'monthly_pace': str(self.pace) if self.pace is not None else None,
            'required_monthly': str(required) if required is not None else None,
            'overdue': bool(target and target < self.today and not self.completed),
            'on_track': (when <= target) if when and target else None,
        }


def statuses(plans, today: date) -> list[GoalStatus]:
    since = today - timedelta(days=PACE_DAYS)
    rows = plans.annotate(
        saved=Sum('contributions__amount'),
        recent=Sum('contributions__amount', filter=Q(contributions__date__gt=since, contributions__date__lte=today)),
        first=Min('contributions__date'),
    )
    result = []
    for plan in rows:
        pace = None
        # A pace needs a month of deposits; one deposit yesterday says nothing yet
        if plan.first and (today - plan.first).days >= 30:
            months = Decimal(min((today - plan.first).days, PACE_DAYS)) / 30
            pace = money(max(plan.recent or ZERO, ZERO) / months)
        result.append(GoalStatus(plan, money(plan.saved), pace, today))
    return result


def emergency_fund(wallet: Wallet, today: date) -> dict:
    """How large an emergency fund should be, given what a month actually costs."""
    from analytics.services import complete_months
    months = complete_months(wallet, today, 6)
    if not months:
        return {'months_of_data': 0, 'monthly_expenses': None, 'targets': []}
    spent = ledger.totals(wallet.transactions.between(months[0].start, months[-1].end)).expense
    monthly = money(spent / len(months))
    return {
        'months_of_data': len(months), 'monthly_expenses': monthly,
        'targets': [{'months': n, 'amount': monthly * n} for n in (3, 6, 12)] if monthly > 0 else [],
    }
