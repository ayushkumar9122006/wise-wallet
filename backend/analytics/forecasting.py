"""
Monthly forecasts.

Every candidate is judged the same way: predict each past month using only the
months before it, and measure the error. The simplest methods are always in the
running, so machine learning is used only when it has earned it on this user's data.
"""
from datetime import date
from decimal import Decimal

import numpy as np
from dateutil.relativedelta import relativedelta
from sklearn.linear_model import Ridge

from core import ledger
from core.money import ZERO, money
from core.periods import month_of

from .services import complete_months, monthly_totals

MIN_MONTHS = 3
#: A year to learn the season from, plus six months to be tested on
MIN_MONTHS_FOR_MODEL = 18
MIN_ERRORS_FOR_RANGE = 6
HISTORY = 36


def _mean_of(count):
    return lambda values, months, target: float(np.mean(values[-count:]))


def _features(months: list[date], origin: date) -> np.ndarray:
    index = np.array([(m.year - origin.year) * 12 + m.month - origin.month for m in months], dtype=float)
    season = 2 * np.pi * np.array([m.month for m in months]) / 12
    return np.column_stack([index / 12, np.sin(season), np.cos(season)])


def _ridge(values, months, target):
    model = Ridge(alpha=1.0).fit(_features(months, months[0]), values)
    return float(model.predict(_features([target], months[0]))[0])


# name: (predict, months needed before it can be used, description)
METHODS = {
    'LAST_MONTH': (lambda values, months, target: float(values[-1]), 1, 'the same as last month'),
    'AVERAGE_3': (_mean_of(3), 3, 'the average of the last 3 months'),
    'AVERAGE_6': (_mean_of(6), 6, 'the average of the last 6 months'),
    'REGRESSION': (_ridge, 12, 'a regression on your long-term trend and time of year'),
}


def forecast_series(values: list[Decimal], months: list[date], targets: list[date]) -> dict:
    """``months`` are the complete months that ``values`` belong to, oldest first."""
    y = [float(v) for v in values]
    usable = {n: m for n, m in METHODS.items()
              if len(y) > m[1] and (n != 'REGRESSION' or len(y) >= MIN_MONTHS_FOR_MODEL)}
    # Compared over months that every candidate could predict, or the comparison is unfair
    first_test = max(needed for _, needed, _ in usable.values())
    tests = range(max(first_test, len(y) - 12), len(y))

    history = {name: [max(predict(y[:i], months[:i], months[i]), 0.0) for i in tests]
               for name, (predict, _, _) in usable.items()}
    errors = {name: [abs(p - y[i]) for p, i in zip(predictions, tests, strict=True)] for name, predictions in history.items()}
    # Ties go to the longer average, which is steadier than repeating one month
    order = ['AVERAGE_3', 'AVERAGE_6', 'LAST_MONTH', 'REGRESSION']
    best = min(usable, key=lambda n: (round(float(np.mean(errors[n])), 2), order.index(n)))
    predict, _, description = METHODS[best]

    margin = float(np.quantile(errors[best], 0.8)) if len(tests) >= MIN_ERRORS_FOR_RANGE else None
    points = []
    for target in targets:
        value = max(predict(y, months, target), 0.0)
        points.append({
            'month': target, 'predicted': _money(value),
            'low': _money(max(value - margin, 0.0)) if margin is not None else None,
            'high': _money(value + margin) if margin is not None else None,
        })
    return {
        'method': best, 'method_description': description, 'points': points,
        'typical_error': _money(float(np.mean(errors[best]))), 'tested_months': len(tests),
        'accuracy': [{'month': months[i], 'actual': values[i], 'predicted': _money(p)}
                     for i, p in zip(tests, history[best], strict=True)],
    }


def _money(value: float) -> Decimal:
    return money(str(round(value, 2)))


def forecast(wallet, today: date, horizon: int = 3) -> dict:
    """This month and the ones after it, for income, expenses and what is left."""
    months = complete_months(wallet, today, HISTORY)
    if len(months) < MIN_MONTHS + 1:
        return {'available': False, 'months_of_data': len(months), 'months_needed': MIN_MONTHS + 1}

    totals = monthly_totals(wallet, months)
    starts = [m.start for m in months]
    this_month = month_of(today)
    targets = [this_month.start + relativedelta(months=n) for n in range(horizon)]
    expense = forecast_series([t.expense for t in totals], starts, targets)
    income = forecast_series([t.income for t in totals], starts, targets)
    actual = ledger.totals(wallet.transactions.between(this_month.start, today))
    return {
        'available': True, 'months_of_data': len(months),
        'history': [{'month': s, 'income': t.income, 'expense': t.expense, 'net': t.net}
                    for s, t in zip(starts, totals, strict=True)],
        'this_month_so_far': {'income': actual.income, 'expense': actual.expense},
        'expense': expense, 'income': income,
        # Always the difference of the two, so the three charts cannot contradict each other
        'savings': [{'month': e['month'], 'predicted': i['predicted'] - e['predicted']}
                    for e, i in zip(expense['points'], income['points'], strict=True)],
        'categories': _category_forecast(wallet, months[-3:]),
        'assumptions': [
            'Only complete months are used; the current month is not.',
            'Transfers are ignored and refunds reduce spending.',
            'Your habits and commitments stay broadly the same.',
            f'Expenses use {expense["method_description"]}; income uses {income["method_description"]}. '
            'Each was chosen because it would have predicted your past months best.',
            'Categories use their average over the last 3 months.',
        ],
    }


def _category_forecast(wallet, months) -> list[dict]:
    """Averages only: a single category rarely has enough data for more."""
    rows = ledger.spending_by_category(wallet.transactions.between(months[0].start, months[-1].end))
    return [{'category_id': r['category_id'], 'name': r['name'], 'color': r['color'],
             'predicted': money(r['total'] / len(months))} for r in rows if r['total'] > ZERO][:8]
