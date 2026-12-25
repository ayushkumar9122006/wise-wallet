from openpyxl import Workbook

from analytics.services import change
from core import ledger
from core.money import ZERO, money
from core.periods import Period, comparable_previous, previous, user_today
from hubModels.models import Transaction
from transactions import exporting


def summary(user, name: str, period: Period) -> dict:
    wallet, today = user.get_wallet(), user_today(user)
    before = comparable_previous(period, name, today)
    rows = wallet.transactions.between(period.start, period.end)
    prior_rows = wallet.transactions.between(before.start, before.end)
    now, then = ledger.totals(rows), ledger.totals(prior_rows)
    elapsed = (min(period.end, today) - period.start).days + 1 if today >= period.start else 0

    prior = {c['category_id']: c['total'] for c in ledger.spending_by_category(prior_rows)}
    categories = ledger.spending_by_category(rows)
    for category in categories:
        category.update(change(category['total'], prior.get(category['category_id'], ZERO)))
    by_month = ledger.totals_by(rows, 'month')
    largest = rows.filter(type=Transaction.EXPENSE, is_refund=False).select_related('label').order_by('-value')[:10]
    return {
        'period': {'name': name, 'start': period.start, 'end': period.end},
        'compared_with': {'start': before.start, 'end': before.end, 'partial': before != previous(period, name)},
        'totals': now.as_dict(),
        'comparison': {'income': change(now.income, then.income), 'expense': change(now.expense, then.expense),
                       'net': change(now.net, then.net)},
        'daily_average': money(now.expense / elapsed) if elapsed > 0 else None,
        'transaction_count': rows.count(),
        'categories': categories,
        'income_sources': ledger.spending_by_category(rows, 'EARNING'),
        'months': [{'month': m, **t.as_dict()} for m, t in sorted(by_month.items())],
        'largest_expenses': [{'id': t.pk, 'title': t.title, 'amount': t.value, 'date': t.date,
                              'category': t.label.name if t.label else None} for t in largest],
    }


def to_xlsx(user, name: str, period: Period) -> bytes:
    data = summary(user, name, period)
    book = Workbook()
    book.remove(book.active)
    rate = data['totals']['savings_rate']
    exporting.add_sheet(book, 'Summary', ['Item', f"{period.start} to {period.end}",
                                          f"{data['compared_with']['start']} to {data['compared_with']['end']}"], [
        ['Income', data['totals']['income'], data['comparison']['income']['previous']],
        ['Expenses', data['totals']['expense'], data['comparison']['expense']['previous']],
        ['Net savings', data['totals']['net'], data['comparison']['net']['previous']],
        ['Savings rate (%)', rate, None],
        ['Currency', user.currency, None],
    ], (22, 26, 26))
    exporting.add_sheet(book, 'Categories', ['Category', 'Spent', 'Share (%)', 'Previous', 'Difference'], [
        [exporting.safe_text(c['name']), c['total'], c['share'], c['previous'], c['difference']]
        for c in data['categories']], (26, 14, 12, 14, 14))
    exporting.add_transactions_sheet(book, user.get_wallet().transactions.between(period.start, period.end)
                                     .select_related('account', 'transfer_account', 'label__parent'))
    return exporting.book_bytes(book)
