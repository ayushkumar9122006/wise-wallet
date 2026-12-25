"""CSV import. ``read`` never writes, so the user can check a preview first."""
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.exceptions import ValidationError

from hubModels.models import PaymentMethod, Transaction

from .exporting import FORMULA_START
from .services import get_or_create_category

MAX_ROWS = 5000
DATE_FORMATS = {'YMD': '%Y-%m-%d', 'DMY': '%d/%m/%Y', 'MDY': '%m/%d/%Y'}
HEADERS = {
    'date': ('date', 'transaction date', 'posted', 'posting date', 'data'),
    'title': ('title', 'description', 'name', 'merchant', 'payee', 'details', 'narration'),
    'amount': ('amount', 'value', 'valor'),
    'debit': ('debit', 'withdrawal', 'money out'),
    'credit': ('credit', 'deposit', 'money in'),
    'type': ('type', 'transaction type'),
    'category': ('category', 'label'),
    'account': ('account',),
    'transfer_to': ('transfer to',),
    'payment_method': ('payment method',),
    'refund': ('refund',),
    'affects_balance': ('affects balance',),
    'notes': ('notes', 'note', 'memo'),
}
TYPES = {
    'expense': 'EXPENSE', 'debit': 'EXPENSE', 'withdrawal': 'EXPENSE',
    'income': 'EARNING', 'earning': 'EARNING', 'credit': 'EARNING', 'deposit': 'EARNING',
    'transfer': 'TRANSFER',
}
METHODS = {name.lower(): value for value, label in PaymentMethod.choices for name in (value, label)}


@dataclass
class Row:
    line: int
    values: dict = field(default_factory=dict)
    category: str = ''
    error: str = ''
    duplicate: bool = False


def _decode(raw: bytes) -> str:
    for encoding in ('utf-8-sig', 'cp1252'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValidationError('The file is not a readable text file. Export it as CSV (UTF-8).')


def parse_amount(text: str, decimal_separator: str) -> Decimal:
    """Accepts signs, currency symbols, thousands separators and (accounting) negatives."""
    negative = text.strip().startswith('(') or '-' in text
    digits = re.sub(r'[^\d.,]', '', text)
    thousands = ',' if decimal_separator == '.' else '.'
    digits = digits.replace(thousands, '').replace(decimal_separator, '.')
    try:
        value = Decimal(digits)
    except InvalidOperation:
        raise ValueError(f'"{text}" is not an amount.') from None
    if value >= Decimal(10) ** 13:
        raise ValueError(f'"{text[:40]}" is too large.')
    if value != value.quantize(Decimal('0.01')):
        raise ValueError(f'"{text[:40]}" has more than two decimals. Check the decimal separator.')
    return -value if negative else value


def parse_date(text: str, date_format: str) -> date:
    normalised = re.sub(r'[./]', '-', re.split(r'[T ]', text.strip())[0])  # Drops a time of day
    try:
        parsed = datetime.strptime(normalised, DATE_FORMATS[date_format].replace('/', '-')).date()
    except ValueError:
        raise ValueError(f'"{text}" is not a date in the chosen format.') from None
    if not 1970 <= parsed.year <= 2100:
        raise ValueError(f'"{text}" is outside the supported years.')
    return parsed


def _clean(text: str | None) -> str:
    text = (text or '').strip()
    # Undo the protection added by our own export
    return text[1:] if text.startswith("'") and text[1:].startswith(FORMULA_START) else text


def read(wallet, raw: bytes, *, account, date_format='YMD', decimal_separator='.') -> list[Row]:
    text = _decode(raw)
    first_line = text.lstrip().partition('\n')[0]
    try:
        table = list(csv.reader(io.StringIO(text, newline=''), delimiter=max(',;\t|', key=first_line.count)))
    except csv.Error:
        raise ValidationError('The file is not a valid CSV file.') from None
    if len(table) < 2:
        raise ValidationError('The file has no rows below the header.')
    if len(table) > MAX_ROWS + 1:
        raise ValidationError(f'Import at most {MAX_ROWS} rows at a time.')

    header = [h.strip().lower() for h in table[0]]
    columns = {key: header.index(name) for key, names in HEADERS.items() for name in names[::-1] if name in header}
    missing = [n for n in ('date', 'title') if n not in columns]
    if not {'amount', 'debit', 'credit'} & columns.keys():
        missing.append('amount')
    if missing:
        raise ValidationError(f"Missing column: {', '.join(missing)}. Found: {', '.join(filter(None, header))}.")

    accounts = {a.name.lower(): a for a in wallet.accounts.all()}
    rows = []
    for line, cells in enumerate(table[1:], start=2):
        if not any(c.strip() for c in cells):
            continue
        cell = {key: _clean(cells[i]) if i < len(cells) else '' for key, i in columns.items()}
        row = Row(line)
        try:
            row.values = _interpret(cell, accounts, account, date_format, decimal_separator)
            row.category = '' if row.values['type'] == 'TRANSFER' else cell.get('category', '')
        except ValueError as error:
            row.error = str(error)
            row.values = {'title': cell.get('title', '')[:200]}
        rows.append(row)
    _flag_duplicates(wallet, rows)
    return rows


def _interpret(cell, accounts, default_account, date_format, separator) -> dict:
    if not cell['title']:
        raise ValueError('The title is empty.')
    if cell.get('amount'):
        amount = parse_amount(cell['amount'], separator)
    elif cell.get('debit') or cell.get('credit'):
        out = parse_amount(cell.get('debit') or '0', separator)
        amount = parse_amount(cell.get('credit') or '0', separator) - abs(out)
    else:
        raise ValueError('The amount is empty.')
    if amount == 0:
        raise ValueError('The amount is zero.')

    if cell.get('type'):
        type_ = TYPES.get(cell['type'].lower())
        if type_ is None:
            raise ValueError(f'"{cell["type"]}" is not a known type. Use income, expense or transfer.')
    else:
        type_ = 'EARNING' if amount > 0 else 'EXPENSE'

    account = default_account
    if cell.get('account'):
        account = accounts.get(cell['account'].lower())
        if account is None:
            raise ValueError(f'You have no account called "{cell["account"]}".')
    target = None
    if type_ == 'TRANSFER':
        target = accounts.get(cell.get('transfer_to', '').lower())
        if target is None or target == account:
            raise ValueError('A transfer needs a different account in "Transfer to".')

    # Files with a type column may still sign expenses, so the sign alone does not mean refund
    return {
        'title': cell['title'][:200], 'value': abs(amount), 'type': type_,
        'date': parse_date(cell['date'], date_format), 'account': account, 'transfer_account': target,
        'is_refund': type_ != 'TRANSFER' and cell.get('refund', '').lower() in ('yes', 'true', '1'),
        'update_wallet': cell.get('affects_balance', '').lower() not in ('no', 'false', '0'),
        'payment_method': METHODS.get(cell.get('payment_method', '').lower(), ''),
        'notes': cell.get('notes', '')[:2000],
    }


def _key(date_, value, type_, title):
    return date_, value, type_, title.strip().lower()


def _flag_duplicates(wallet, rows):
    """
    Counted, not just matched: two identical coffees in the file with one already
    saved means exactly one of them is a duplicate.
    """
    valid = [r for r in rows if not r.error]
    if not valid:
        return
    dates = [r.values['date'] for r in valid]
    existing = Counter(
        _key(*item) for item in Transaction.objects.filter(wallet=wallet).between(min(dates), max(dates))
        .values_list('date', 'value', 'type', 'title')
    )
    for row in valid:
        key = _key(row.values['date'], row.values['value'], row.values['type'], row.values['title'])
        if existing[key] > 0:
            existing[key] -= 1
            row.duplicate = True


@transaction.atomic
def save(wallet, rows: list[Row], *, skip_duplicates=True) -> int:
    chosen = [r for r in rows if not r.error and not (r.duplicate and skip_duplicates)]
    categories = {}
    for row in chosen:
        key = (row.category.lower(), row.values['type'])
        if row.category and key not in categories:
            category = get_or_create_category(wallet, row.category, row.values['type'])
            if category.kind not in ('ANY', row.values['type']):
                category.kind = 'ANY'
                category.save(update_fields=['kind'])
            categories[key] = category
    Transaction.objects.bulk_create([
        Transaction(wallet=wallet, label=categories.get((r.category.lower(), r.values['type'])), **r.values)
        for r in chosen
    ], batch_size=500)
    return len(chosen)
