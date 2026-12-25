"""Dashboard, trends, insights and unusual spending. All figures come from ``core.ledger``."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from statistics import median

from dateutil.relativedelta import relativedelta
from django.db.models import Min

from budgets import services as budget_services
from core import ledger
from core.money import ZERO, format_money, money, percent
from core.periods import CALENDAR, Period, comparable_previous, month_of, months_back, previous, user_today, week_of
from recurring import services as recurring_services
from savings import services as savings_services


def complete_months(wallet, today: date, limit: int) -> list[Period]:
    """
    Up to ``limit`` finished months with data. The first month is dropped if
    recording started partway through it, since it would understate spending.
    """
    first = wallet.transactions.exclude(type='TRANSFER').aggregate(first=Min('date'))['first']
    if first is None:
        return []
    start = first if first.day <= 7 else first + relativedelta(months=1, day=1)
    return [m for m in months_back(today, limit) if m.end >= start]


def monthly_totals(wallet, months: list[Period]) -> list[ledger.Totals]:
    if not months:
        return []
    by_month = ledger.totals_by(wallet.transactions.between(months[0].start, months[-1].end), 'month')
    return [by_month.get(m.start, ledger.Totals(ZERO, ZERO)) for m in months]


def change(current: Decimal, before: Decimal) -> dict:
    return {'previous': before, 'difference': current - before,
            'percent': percent(current - before, before)}


def cash_flow(wallet, period: Period) -> dict:
    """Income and expense per day, week or month, whichever gives a readable number of points."""
    by_day = ledger.totals_by(wallet.transactions.between(period.start, period.end), 'date')
    unit = 'day' if period.days <= 31 else 'week' if period.days <= 120 else 'month'
    bucket = {'day': lambda d: d, 'week': lambda d: week_of(d).start, 'month': lambda d: month_of(d).start}[unit]
    sums = defaultdict(lambda: [ZERO, ZERO])
    day = period.start
    while day <= period.end:  # Create empty buckets, so gaps show as zero
        sums[max(bucket(day), period.start)]
        day += timedelta(days=1)
    for day, totals in by_day.items():
        entry = sums[max(bucket(day), period.start)]
        entry[0] += totals.income
        entry[1] += totals.expense
    return {'unit': unit, 'points': [
        {'date': start, 'income': i, 'expense': e, 'net': i - e} for start, (i, e) in sorted(sums.items())]}


def dashboard(user, name: str, period: Period) -> dict:
    wallet, today = user.get_wallet(), user_today(user)
    before = comparable_previous(period, name, today)
    current_rows = wallet.transactions.between(period.start, period.end)
    current = ledger.totals(current_rows)
    prior = ledger.totals(wallet.transactions.between(before.start, before.end))
    worth = ledger.net_worth(wallet)
    budgets = budget_services.statuses(wallet, today)
    goals = savings_services.statuses(wallet.saving_plans.filter(active=True), today)
    return {
        'period': {'name': name, 'start': period.start, 'end': period.end},
        'compared_with': {'start': before.start, 'end': before.end,
                          'partial': before != previous(period, name)},
        **worth,
        'totals': current.as_dict(),
        'comparison': {
            'income': change(current.income, prior.income), 'expense': change(current.expense, prior.expense),
            'net': change(current.net, prior.net), 'savings_rate': prior.savings_rate,
        },
        'cash_flow': cash_flow(wallet, period),
        'categories': ledger.spending_by_category(current_rows),
        'upcoming': recurring_services.upcoming(wallet, today)[:6],
        'budgets': [
            {'id': s.budget.pk, 'name': s.budget.name, 'color': s.budget.category.color if s.budget.category else None,
             **s.as_dict()} for s in sorted(budgets, key=lambda s: -s.percent) if s.state not in ('ENDED', 'UPCOMING')
        ][:6],
        'goals': [{'id': g.plan.pk, 'name': g.plan.title, 'target_amount': g.plan.amount, **g.as_dict()}
                  for g in goals if not g.completed][:4],
        'health': health(wallet, today, worth, budgets),
        'has_data': wallet.transactions.exists(),
        'needs_review': wallet.transactions.filter(imported=True).count(),
    }


def _indicator(key, label, value, unit, bands, explanation, higher_is_better=True):
    """``bands`` are the limits for GOOD and FAIR."""
    if value is None:
        status = 'UNKNOWN'
    else:
        good, fair = bands
        meets = (lambda limit: value >= limit) if higher_is_better else (lambda limit: value <= limit)
        status = 'GOOD' if meets(good) else 'FAIR' if meets(fair) else 'POOR'
    return {'key': key, 'label': label, 'value': value, 'unit': unit, 'status': status, 'explanation': explanation}


def health(wallet, today, worth, budgets) -> list[dict]:
    """
    Separate indicators with visible rules, rather than one score that would hide
    what it is made of. Based on the last three complete months.
    """
    months = complete_months(wallet, today, 3)
    totals = monthly_totals(wallet, months)
    income = sum((t.income for t in totals), ZERO)
    expense = sum((t.expense for t in totals), ZERO)
    monthly = expense / len(months) if months else ZERO
    cover = (max(worth['total_balance'], ZERO) / monthly).quantize(Decimal('0.1')) if monthly > 0 else None
    active = [s for s in budgets if s.state not in ('ENDED', 'UPCOMING')]
    kept = percent(sum(s.state != 'EXCEEDED' for s in active), len(active))
    span = f'the last {len(months)} complete month{"s" if len(months) != 1 else ""}'
    return [
        _indicator('savings_rate', 'Savings rate', percent(income - expense, income), 'percent', (20, 5),
                   f'Share of income kept over {span}. 20% or more is good.' if income else
                   'Needs a complete month with income.'),
        _indicator('emergency_cover', 'Emergency cover', cover, 'months', (3, 1),
                   'How long your available balance would cover typical spending. 3 months or more is good.'
                   if cover is not None else 'Needs a complete month of spending.'),
        _indicator('debt_ratio', 'Debt to assets', percent(worth['liabilities'], worth['assets']), 'percent', (30, 60),
                   'What you owe as a share of what you own. 30% or less is good.' if worth['assets'] > 0 else
                   'Add your accounts, including loans and cards, to see this.', higher_is_better=False),
        _indicator('budgets_kept', 'Budgets on track', kept, 'percent', (100, 75),
                   f'{sum(s.state != "EXCEEDED" for s in active)} of {len(active)} budgets are within their limit.'
                   if active else 'Create a budget to see this.'),
    ]


def trends(wallet, today: date) -> dict:
    """The last 12 complete months, how categories moved, and which weekdays cost most."""
    months = complete_months(wallet, today, 12)
    totals = monthly_totals(wallet, months)
    result = {
        'months': [{'month': m.start, **t.as_dict()} for m, t in zip(months, totals, strict=True)],
        'categories': [], 'weekdays': [], 'compared_months': 0,
    }
    if not months:
        return result

    span = min(len(months) // 2, 3)
    if span:
        recent, earlier = months[-span:], months[-2 * span:-span]
        now = ledger.spending_by_category(wallet.transactions.between(recent[0].start, recent[-1].end))
        then = {c['category_id']: c['total'] for c in ledger.spending_by_category(
            wallet.transactions.between(earlier[0].start, earlier[-1].end))}
        seen = {c['category_id'] for c in now}
        gone = [c for c in ledger.spending_by_category(wallet.transactions.between(earlier[0].start, earlier[-1].end))
                if c['category_id'] not in seen]
        rows = [{'category_id': c['category_id'], 'name': c['name'], 'color': c['color'],
                 'average': money(c['total'] / span),
                 'previous_average': money(then.get(c['category_id'], ZERO) / span)} for c in now]
        rows += [{'category_id': c['category_id'], 'name': c['name'], 'color': c['color'], 'average': ZERO,
                  'previous_average': money(c['total'] / span)} for c in gone]
        for row in rows:
            row['difference'] = row['average'] - row['previous_average']
            row['percent'] = percent(row['difference'], row['previous_average'])
        result['categories'] = sorted(rows, key=lambda r: -abs(r['difference']))[:10]
        result['compared_months'] = span

    window = Period(months[-min(len(months), 6)].start, months[-1].end)
    by_day = ledger.totals_by(wallet.transactions.filter(recurring=None).between(window.start, window.end), 'date')
    spent, count = [ZERO] * 7, [0] * 7
    day = window.start
    while day <= window.end:
        count[day.weekday()] += 1
        spent[day.weekday()] += by_day[day].expense if day in by_day else ZERO
        day += timedelta(days=1)
    names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    result['weekdays'] = [{'day': n, 'average': money(s / c)} for n, s, c in zip(names, spent, count, strict=True)]
    return result


MIN_HISTORY = 8


def unusual_transactions(wallet, today: date, days: int = 60) -> list[dict]:
    """
    Expenses far above what is normal for their category.

    Uses the median and the median absolute deviation instead of mean and standard
    deviation, because a single huge purchase would inflate those and hide itself.
    Scheduled payments are skipped: they are expected by definition.
    """
    since = today - timedelta(days=365)
    rows = (wallet.transactions.expenses().filter(is_refund=False, recurring=None, label__isnull=False)
            .between(since, today).order_by('date', 'id')
            .values('id', 'title', 'value', 'date', 'label_id', 'label__name', 'label__color'))
    groups = defaultdict(list)
    for row in rows:
        groups[row['label_id']].append(row)

    found = []
    for group in groups.values():
        for row in group:
            if (today - row['date']).days > days:
                continue
            others = [r['value'] for r in group if r['id'] != row['id']]
            if len(others) < MIN_HISTORY:
                continue
            typical = median(others)
            spread = median(abs(v - typical) for v in others)
            # Never narrower than 10% of typical, or regular prices would flag cents
            score = Decimal('0.6745') * (row['value'] - typical) / max(spread, typical / 10, Decimal('0.01'))
            if score > Decimal('3.5') and row['value'] > typical * 2:
                found.append({
                    'transaction_id': row['id'], 'title': row['title'], 'amount': row['value'], 'date': row['date'],
                    'category': row['label__name'], 'color': row['label__color'], 'typical': money(typical),
                    'times_typical': (row['value'] / typical).quantize(Decimal('0.1')), 'compared_with': len(others),
                })
    return sorted(found, key=lambda f: (-f['date'].toordinal(), -f['amount']))


def insights(user) -> list[dict]:
    """
    Short observations about this month, most important first. Each is a rule over
    computed figures, so it can always be explained and traced.
    """
    wallet, today = user.get_wallet(), user_today(user)
    month = month_of(today)
    before = comparable_previous(month, 'month', today)
    rows, prior_rows = (wallet.transactions.between(p.start, p.end) for p in (month, before))
    now, then = ledger.totals(rows), ledger.totals(prior_rows)
    found = []

    def fmt(amount):
        return format_money(amount, user.currency)

    def add(priority, key, tone, title, body, link):
        found.append((priority, {'key': key, 'tone': tone, 'title': title, 'body': body, 'link': link}))

    for status in budget_services.statuses(wallet, today):
        if status.state == 'EXCEEDED':
            add(0, f'budget-{status.budget.pk}', 'NEGATIVE', f'{status.budget.name} is over budget',
                f'You have spent {fmt(status.spent)} of {fmt(status.limit)}, {fmt(-status.remaining)} over.', '/budgets')

    prior_categories = {c['category_id']: c for c in ledger.spending_by_category(prior_rows)}
    for category in ledger.spending_by_category(rows):
        old = prior_categories.get(category['category_id'], {}).get('total', ZERO)
        rise = category['total'] - old
        # Both a large relative rise and one that matters to the month as a whole
        if old > 0 and rise > old / 4 and rise > now.expense / 20:
            add(2, f'category-{category["category_id"]}', 'NEGATIVE',
                f'{category["name"]} is up {percent(rise, old):.0f}%',
                f'{fmt(category["total"])} so far, against {fmt(old)} at the same point last month.', '/analytics')

    if then.expense > 0 and now.expense > 0:
        drop = percent(then.expense - now.expense, then.expense)
        if drop >= 10:
            add(3, 'spending-down', 'POSITIVE', f'Spending is down {drop:.0f}%',
                f'{fmt(now.expense)} so far, against {fmt(then.expense)} at the same point last month.', '/analytics')
    if now.income > 0 and now.net < 0:
        add(1, 'negative-month', 'NEGATIVE', 'You have spent more than you earned this month',
            f'{fmt(now.expense)} out and {fmt(now.income)} in, a gap of {fmt(-now.net)}.', '/reports')

    for item in unusual_transactions(wallet, today, days=14)[:2]:
        add(1, f'unusual-{item["transaction_id"]}', 'NEUTRAL', f'Unusually large: {item["title"]}',
            f'{fmt(item["amount"])} is {item["times_typical"]} times your typical {item["category"]} expense.',
            '/analytics')

    committed = recurring_services.commitments(wallet)['monthly_expense']
    months = complete_months(wallet, today, 3)
    if committed > 0 and months:
        totals = monthly_totals(wallet, months)
        share = percent(committed, sum((t.income for t in totals), ZERO) / len(months))
        if share and share >= 30:
            add(4, 'commitments', 'NEUTRAL', f'{share:.0f}% of your income is already committed',
                f'Active recurring payments come to about {fmt(committed)} a month.', '/recurring')
    return [insight for _, insight in sorted(found, key=lambda f: f[0])][:6]


def resolve_period(params, today: date) -> tuple[str, Period]:
    """Reads ``period`` with an optional ``date``, or ``start`` and ``end``."""
    from rest_framework.exceptions import ValidationError
    try:
        if params.get('start') or params.get('end'):
            period = Period(date.fromisoformat(params.get('start') or ''), date.fromisoformat(params.get('end') or ''))
            if period.days < 1 or period.days > 3660 or period.start.year < 1970:
                raise ValidationError('The end date must follow the start date by at most ten years.')
            return 'custom', period
        name = params.get('period') or 'month'
        anchor = date.fromisoformat(params['date']) if params.get('date') else today
        if not 1970 <= anchor.year <= 2100:
            raise ValidationError('Use a date between 1970 and 2100.')
        return name, CALENDAR[name](anchor)
    except ValueError:
        raise ValidationError('Dates must be given as YYYY-MM-DD.') from None
    except KeyError:
        raise ValidationError(f"The period must be one of: {', '.join(CALENDAR)}.") from None
