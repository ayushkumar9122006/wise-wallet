"""Reads Brazilian PIX receipts (PDF) issued by supported banks."""
import re
from datetime import date, datetime
from decimal import Decimal

from pypdf import PdfReader
from rest_framework.exceptions import ValidationError

UNREADABLE = 'The document could not be read. Is it a payment receipt from the bank you chose?'


def _amount(text: str) -> Decimal:
    """Brazilian notation: 1.234,56"""
    match = re.search(r'(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?(?!\d)', text)
    if not match:
        raise ValidationError(UNREADABLE)
    return Decimal(f"{match[1].replace('.', '')}.{match[2] or '00'}")


def _date(text: str) -> date:
    match = re.search(r'\d{2}/\d{2}/\d{4}', text)
    if not match:
        raise ValidationError(UNREADABLE)
    try:
        return datetime.strptime(match[0], '%d/%m/%Y').date()
    except ValueError:
        raise ValidationError(UNREADABLE) from None


def parse_santander(text: str) -> dict:
    lines = [line.strip() for line in text.splitlines()]
    try:
        return {'value': _amount(lines[lines.index('Valor pago') + 1]),
                'date': _date(lines[lines.index('Data e hora da transação') + 1])}
    except (ValueError, IndexError):
        raise ValidationError(UNREADABLE) from None


def parse_banco_do_brasil(text: str) -> dict:
    found = {}
    for line in text.splitlines():
        label, _, value = line.strip().partition(':')
        if label == 'VALOR':
            found['value'] = _amount(value)
        elif label == 'DATA':
            found['date'] = _date(value)
    if len(found) != 2:
        raise ValidationError(UNREADABLE)
    return found


PARSERS = {'Santander': parse_santander, 'Banco do Brasil': parse_banco_do_brasil}


def read(file, institution: str) -> dict:
    parser = PARSERS.get(institution)
    if parser is None:
        raise ValidationError(f"Unsupported bank. Choose one of: {', '.join(PARSERS)}.")
    try:
        text = PdfReader(file).pages[0].extract_text()
    except Exception:  # pypdf raises many unrelated types on malformed files
        raise ValidationError(UNREADABLE) from None
    return parser(text)
