"""
The only place that turns transactions into totals.

Dashboard, budgets, reports, forecasts and the assistant all use these functions,
so they always agree. Rules: transfers are neither income nor expense, refunds
subtract from their type, and unreviewed imports with no type count for nothing.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Q, Sum, When
from django.db.models.functions import Coalesce, TruncMonth

from core.money import ZERO, money, percent
from hubModels.models import Account, Transaction

MONEY_FIELD = DecimalField(max_digits=18, decimal_places=2)
SIGNED = Case(When(is_refund=True, then=-F('value')), default=F('value'), output_field=MONEY_FIELD)
INCOME = Coalesce(Sum(SIGNED, filter=Q(type='EARNING')), ZERO, output_field=MONEY_FIELD)
SPENT = Coalesce(Sum(SIGNED, filter=Q(type='EXPENSE')), ZERO, output_field=MONEY_FIELD)


@dataclass(frozen=True)
class Totals:
    income: Decimal
    expense: Decimal

    @property
    def net(self) -> Decimal:
        return self.income - self.expense

    @property
    def savings_rate(self) -> Decimal | None:
        return percent(self.net, self.income)

    def as_dict(self):
        return {'income': self.income, 'expense': self.expense, 'net': self.net, 'savings_rate': self.savings_rate}


def totals(transactions) -> Totals:
    row = transactions.order_by().aggregate(income=INCOME, expense=SPENT)
    return Totals(money(row['income']), money(row['expense']))


def totals_by(transactions, field: str) -> dict:
    """``{group: Totals}`` for a column such as ``date``, or ``month``."""
    if field == 'month':
        transactions = transactions.annotate(month=TruncMonth('date'))
    rows = transactions.order_by().values(field).annotate(income=INCOME, expense=SPENT)
    return {row[field]: Totals(money(row['income']), money(row['expense'])) for row in rows}


def spending_by_category(transactions, type_='EXPENSE') -> list[dict]:
    """
    Totals per top-level category, largest first, with subcategories rolled up.
    Uncategorised spending is included rather than silently missing.
    """
    rows = (
        transactions.filter(type=type_).order_by()
        .values('label_id', 'label__name', 'label__color', 'label__parent_id',
                'label__parent__name', 'label__parent__color')
        .annotate(total=Sum(SIGNED))
    )
    groups: dict = {}
    for row in rows:
        amount = money(row['total'])
        has_parent = row['label__parent_id'] is not None
        prefix = 'label__parent__' if has_parent else 'label__'
        key = row['label__parent_id'] if has_parent else row['label_id']
        group = groups.setdefault(key, {
            'category_id': key,
            'name': row[f'{prefix}name'] or 'Uncategorised',
            'color': row[f'{prefix}color'],
            'total': ZERO,
            'children': [],
        })
        group['total'] += amount
        if has_parent:
            group['children'].append({'category_id': row['label_id'], 'name': row['label__name'], 'total': amount})
    # A category that is net refunded has no share of spending
    whole = sum((g['total'] for g in groups.values() if g['total'] > 0), ZERO)
    for group in groups.values():
        group['share'] = percent(max(group['total'], ZERO), whole)
        group['children'].sort(key=lambda c: -c['total'])
    return sorted(groups.values(), key=lambda g: (-g['total'], g['name']))


def account_balances(wallet) -> dict[int, Decimal]:
    balances = defaultdict(lambda: ZERO)
    for pk, opening in wallet.accounts.values_list('pk', 'opening_balance'):
        balances[pk] = opening
    counted = Transaction.objects.filter(wallet=wallet, update_wallet=True).order_by()
    effect = Case(When(type='EARNING', then=SIGNED), When(type__in=['EXPENSE', 'TRANSFER'], then=-SIGNED),
                  default=ZERO, output_field=MONEY_FIELD)
    for row in counted.values('account_id').annotate(total=Sum(effect)):
        balances[row['account_id']] += money(row['total'])
    for row in counted.filter(type='TRANSFER').values('transfer_account_id').annotate(total=Sum('value')):
        balances[row['transfer_account_id']] += money(row['total'])
    return {pk: money(value) for pk, value in balances.items()}


def net_worth(wallet, balances=None) -> dict:
    balances = account_balances(wallet) if balances is None else balances
    result = {'total_balance': ZERO, 'assets': ZERO, 'liabilities': ZERO, 'net_worth': ZERO}
    for account in wallet.accounts.all():
        balance = balances[account.pk]
        result['net_worth'] += balance
        # By sign, not by kind: an overdraft is a debt and a card in credit is an asset
        if balance >= 0:
            result['assets'] += balance
        else:
            result['liabilities'] -= balance
        if account.kind in Account.LIQUID and not account.archived:
            result['total_balance'] += balance
    return result


def set_balance(account: Account, target: Decimal) -> None:
    """
    Make the balance equal ``target`` by moving the opening balance, so a
    correction never shows up as income or spending.
    """
    current = account_balances(account.wallet)[account.pk]
    Account.objects.filter(pk=account.pk).update(opening_balance=F('opening_balance') + (money(target) - current))
    account.refresh_from_db()
