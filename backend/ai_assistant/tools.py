"""
What the assistant is able to look up.

Each tool is read-only, bound to one user, and computes its answer with the same
services as the rest of the app. None accepts a user, an id or a query, so neither
the model nor text hidden in a transaction title can reach anyone else's data.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from analytics import forecasting
from analytics import services as analytics
from budgets import services as budgets
from core import ledger
from core.money import ZERO, format_money, money, percent
from core.periods import Period, comparable_previous, month_of, previous, user_today, year_of
from recurring import services as recurring
from savings import services as savings

PERIODS = {
    'this_month': 'This month', 'last_month': 'Last month', 'last_30_days': 'Last 30 days',
    'last_90_days': 'Last 90 days', 'this_year': 'This year', 'last_12_months': 'Last 12 months',
}
PERIOD = {'type': 'string', 'enum': list(PERIODS), 'description': 'Which dates to cover'}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict
    run: Callable[..., dict]

    @property
    def schema(self) -> dict:
        return {'type': 'object', 'properties': self.parameters, 'required': list(self.parameters),
                'additionalProperties': False}


class ToolError(Exception):
    """A message the model can act on."""


def row(label, value, kind='money', hint=''):
    """One line of a fact card. ``kind``: money, percent, date or text."""
    return {'label': label, 'value': str(value) if value is not None else None, 'kind': kind, 'hint': hint}


def card(title, rows, subtitle='', note=''):
    return {'title': title, 'subtitle': subtitle, 'rows': rows, 'note': note}


class Toolbox:
    def __init__(self, user):
        self.user = user
        self.wallet = user.get_wallet()
        self.today = user_today(user)
        self.tools = {t.name: t for t in (
            Tool('period_summary', 'Income, expenses, net savings and savings rate for a period, and how they compare '
                 'with the period before it.', {'period': PERIOD}, self.period_summary),
            Tool('spending_by_category', 'Expenses per category for a period, largest first, with each share of spending '
                 'and of income.', {'period': PERIOD}, self.spending_by_category),
            Tool('category_detail', 'Spending in one category compared with the previous period, its usual monthly level '
                 'and any budget. Use it to judge overspending.',
                 {'category': {'type': 'string', 'description': "The user's own category name, or part of it"},
                  'period': PERIOD}, self.category_detail),
            Tool('recurring_payments', 'Active recurring payments with their average monthly cost, largest first, and '
                 'what is due in the next 30 days.', {}, self.recurring_payments),
            Tool('forecast', 'Predicted expenses, income and savings for this month and next, with the method and its '
                 'past error.', {}, self.forecast),
            Tool('budget_status', 'Every active budget: spent, limit, remaining.', {}, self.budget_status),
            Tool('savings_goals', 'Savings goals: saved, target, and the estimated completion date.', {}, self.savings_goals),
            Tool('balances', 'Account balances, assets, liabilities and net worth.', {}, self.balances),
            Tool('find_transactions', 'Up to 15 of the largest transactions whose title, notes or category contain some '
                 'text, and their total.',
                 {'text': {'type': 'string', 'description': 'Text to look for. Empty for all'}, 'period': PERIOD},
                 self.find_transactions),
            Tool('savings_opportunities', 'Where spending could fall: categories above their usual level, exceeded '
                 'budgets and the largest recurring payments.', {}, self.savings_opportunities),
        )}

    def call(self, name: str, arguments: dict) -> dict:
        tool = self.tools.get(name)
        if tool is None:
            raise ToolError(f'There is no tool called {name}.')
        if not isinstance(arguments, dict) or set(arguments) != set(tool.parameters):
            raise ToolError(f'{name} takes exactly these arguments: {", ".join(tool.parameters) or "none"}.')
        for key, value in arguments.items():
            allowed = tool.parameters[key].get('enum')
            if not isinstance(value, str) or len(value) > 100 or (allowed and value not in allowed):
                raise ToolError(f'Invalid value for {key}.')
        return tool.run(**arguments)

    # --- helpers ---------------------------------------------------------------

    def _dates(self, name: str) -> tuple[Period, Period, str]:
        """The period, a fair one to compare it with, and how to describe that comparison."""
        today = self.today
        month, year = month_of(today), year_of(today)
        if name in ('this_month', 'this_year'):
            unit, whole = ('month', month) if name == 'this_month' else ('year', year)
            return Period(whole.start, today), comparable_previous(whole, unit, today), f'same point last {unit}'
        if name == 'last_month':
            last = previous(month, 'month')
            return last, previous(last, 'month'), 'the month before'
        if name == 'last_12_months':
            period = Period(today - relativedelta(years=1) + timedelta(days=1), today)
        else:
            period = Period(today - timedelta(days=int(name.split('_')[1]) - 1), today)
        return period, previous(period, 'custom'), 'the period before'

    def _rows(self, period: Period):
        return self.wallet.transactions.between(period.start, period.end)

    @staticmethod
    def _span(period: Period) -> str:
        return f'{period.start:%d %b %Y} – {period.end:%d %b %Y}'

    # --- tools -----------------------------------------------------------------

    def period_summary(self, period):
        dates, before, versus = self._dates(period)
        now, then = ledger.totals(self._rows(dates)), ledger.totals(self._rows(before))
        return card(PERIODS[period], [
            row('Income', now.income), row('Expenses', now.expense), row('Net savings', now.net),
            row('Savings rate', now.savings_rate, 'percent'),
            row(f'Expenses, {versus}', then.expense),
            row('Difference in expenses', now.expense - then.expense, 'money', 'positive means spending rose'),
            row('Change in expenses', percent(now.expense - then.expense, then.expense), 'percent'),
            row(f'Income, {versus}', then.income), row(f'Net savings, {versus}', then.net),
        ], self._span(dates))

    def spending_by_category(self, period):
        dates, _, _ = self._dates(period)
        income = ledger.totals(self._rows(dates)).income
        categories = ledger.spending_by_category(self._rows(dates))
        return card(f'Spending by category, {PERIODS[period].lower()}', [
            row(c['name'], c['total'], 'money', ', '.join(filter(None, [
                f'{c["share"]}% of spending' if c['share'] is not None else '',
                f'{percent(c["total"], income)}% of income' if income > 0 else ''])))
            for c in categories[:10]
        ], self._span(dates), '' if categories else 'No expenses in this period.')

    def category_detail(self, category, period):
        wanted = category.strip().lower()
        labels = list(self.wallet.labels.all())
        match = (next((x for x in labels if x.name.lower() == wanted), None)
                 or next((x for x in labels if wanted and (wanted in x.name.lower() or x.name.lower() in wanted)), None))
        if match is None:
            raise ToolError('No such category. The categories are: ' + ', '.join(x.name for x in labels[:60]))
        dates, before, versus = self._dates(period)
        now, then = (ledger.totals(self._rows(p).in_category(match)).expense for p in (dates, before))
        rows = [row('Spent', now), row(f'Spent, {versus}', then), row('Difference', now - then),
                row('Change', percent(now - then, then), 'percent')]
        months = analytics.complete_months(self.wallet, self.today, 3)
        if months:
            span = Period(months[0].start, months[-1].end)
            usual = money(ledger.totals(self._rows(span).in_category(match)).expense / len(months))
            rows.append(row('Usual per month', usual, 'money', f'average of the last {len(months)} complete months'))
        for status in budgets.statuses(self.wallet, self.today):
            if status.budget.category_id == match.pk:
                rows += self._budget_rows(status, 'Budget: ')
        return card(f'{match.name}, {PERIODS[period].lower()}', rows, self._span(dates))

    def _money(self, amount):
        return format_money(amount, self.wallet.user.currency)

    def recurring_payments(self):
        schedules = [s for s in self.wallet.recurring.filter(is_active=True, type='EXPENSE', next_date__isnull=False)]
        schedules.sort(key=lambda s: -recurring.monthly_cost(s))
        due = [i for i in recurring.upcoming(self.wallet, self.today) if i['type'] == 'EXPENSE']
        rows = [row(s.title, recurring.monthly_cost(s), 'money', f'{s.get_frequency_display().lower()}, next {s.next_date:%d %b}')
                for s in schedules[:10]]
        if schedules:
            rows += [row('Total per month', recurring.commitments(self.wallet)['monthly_expense']),
                     row('Due in the next 30 days', sum((i['amount'] for i in due), ZERO))]
        return card('Recurring payments', rows, 'Average cost per month',
                    '' if schedules else 'No active recurring payments.')

    def forecast(self):
        data = forecasting.forecast(self.wallet, self.today, horizon=2)
        if not data['available']:
            return card('Forecast', [], note=f'A forecast needs {data["months_needed"]} complete months of data. '
                                             f'There are {data["months_of_data"]} so far.')
        rows = []
        for i, label in enumerate(('this month', 'next month')):
            expense = data['expense']['points'][i]
            hint = ''
            if expense['low'] is not None:
                hint = f'most likely {self._money(expense["low"])} to {self._money(expense["high"])}'
            rows += [row(f'Expenses {label}', expense['predicted'], 'money', hint),
                     row(f'Income {label}', data['income']['points'][i]['predicted']),
                     row(f'Savings {label}', data['savings'][i]['predicted'])]
        rows.append(row('Typical error on past months', data['expense']['typical_error'], 'money', 'for expenses'))
        return card('Forecast', rows, f'Based on {data["months_of_data"]} complete months',
                    f'An estimate, not a guarantee. Expenses use {data["expense"]["method_description"]}.')

    @staticmethod
    def _budget_rows(status, prefix=''):
        return [row(f'{prefix}{status.budget.name}', status.spent, 'money',
                    f'{status.percent}% of {status.limit}, {status.remaining} left' if status.remaining >= 0
                    else f'{status.percent}% of {status.limit}, over by {-status.remaining}')]

    def budget_status(self):
        active = [s for s in budgets.statuses(self.wallet, self.today) if s.state not in ('ENDED', 'UPCOMING')]
        active.sort(key=lambda s: -s.percent)
        return card('Budgets', [r for s in active for r in self._budget_rows(s)], 'Spent in the current period',
                    '' if active else 'No active budgets.')

    def savings_goals(self):
        goals = savings.statuses(self.wallet.saving_plans.filter(active=True), self.today)
        rows = []
        for goal in goals:
            when, basis = goal.estimate()
            hint = f'{goal.percent}% of {self._money(goal.plan.amount)}'
            if when:
                hint += f', expected {when:%B %Y} at your {"actual" if basis == "ACTUAL" else "planned"} pace'
            rows.append(row(goal.plan.title, goal.saved, 'money', hint))
        return card('Savings goals', rows, 'Saved so far', '' if goals else 'No active savings goals.')

    def balances(self):
        balances = ledger.account_balances(self.wallet)
        worth = ledger.net_worth(self.wallet, balances)
        accounts = self.wallet.accounts.filter(archived=False)
        return card('Accounts', [
            *(row(a.name, balances[a.pk], 'money', a.get_kind_display()) for a in accounts[:15]),
            row('Available balance', worth['total_balance']), row('Assets', worth['assets']),
            row('Liabilities', worth['liabilities']), row('Net worth', worth['net_worth']),
        ], note='Net worth includes only the accounts recorded in the app.')

    def find_transactions(self, text, period):
        from django.db.models import Q
        dates, _, _ = self._dates(period)
        rows = self._rows(dates).exclude(type=None).select_related('label')
        if text.strip():
            term = text.strip()
            rows = rows.filter(Q(title__icontains=term) | Q(notes__icontains=term) | Q(label__name__icontains=term))
        totals, count = ledger.totals(rows), rows.count()
        names = {'EXPENSE': 'expense', 'EARNING': 'income', 'TRANSFER': 'transfer'}
        return card(f'Transactions matching "{text.strip()}"' if text.strip() else 'Largest transactions', [
            *(row(t.title, t.value, 'money', f'{t.date:%d %b %Y}, {names[t.type]}{" refund" if t.is_refund else ""}')
              for t in rows.order_by('-value', '-date')[:15]),
            row('Total expenses', totals.expense), row('Total income', totals.income),
            row('Number of transactions', count, 'text'),
        ] if count else [], f'{PERIODS[period]}, {self._span(dates)}', '' if count else 'Nothing found.')

    def savings_opportunities(self):
        rows = []
        for item in analytics.trends(self.wallet, self.today)['categories']:
            if item['difference'] > 0 and item['previous_average'] > 0:
                rows.append(row(f'{item["name"]} rose by', item['difference'], 'money',
                                f'per month, from {item["previous_average"]} to {item["average"]}'))
        rows = rows[:4]
        for status in budgets.statuses(self.wallet, self.today):
            if status.state == 'EXCEEDED':
                rows.append(row(f'{status.budget.name} is over budget by', -status.remaining))
        schedules = sorted(self.wallet.recurring.filter(is_active=True, type='EXPENSE', next_date__isnull=False),
                           key=recurring.monthly_cost, reverse=True)
        rows += [row(f'{s.title} costs', recurring.monthly_cost(s), 'money', 'per month') for s in schedules[:3]]
        months = analytics.complete_months(self.wallet, self.today, 3)
        if months:
            top = ledger.spending_by_category(self._rows(Period(months[0].start, months[-1].end)))[:3]
            rows += [row(f'{c["name"]}, usual per month', money(c['total'] / len(months))) for c in top]
        return card('Where you could save', rows, note='' if rows else 'More history is needed to find patterns.')
