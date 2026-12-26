"""
Reads receipts with Tesseract, on this machine: images are not sent anywhere.

Everything returned is a guess for the user to check. ``warnings`` says what looks doubtful.
"""
import re
import shutil
from datetime import date, datetime
from decimal import Decimal

import pytesseract
from PIL import Image, ImageOps

TIMEOUT_SECONDS = 20
AMOUNT = r'(?<![\d.,/-])(\d{1,3}(?:[.,\s]\d{3})+[.,]\d{2}|\d+[.,]\d{2})(?![\d%/-])'
# Strongest first; matched as whole words, so "subtotal" is not "total"
TOTAL_WORDS = [r'grand\s*total|amount\s*due|total\s*due|balance\s*due|total\s*to\s*pay|total\s*amount|net\s*payable',
               r'total']
NOT_TOTAL = re.compile(r'sub\s*-?\s*total|total\s*(tax|vat|gst|savings?|discount|items?|qty)|tax\s*total', re.I)
NOT_ITEM = re.compile(r'total|tax|vat|gst|change|cash|card|visa|mastercard|debit|credit|tender|balance|discount|round'
                      r'|payment|paid|amount|due|tip|service', re.I)
NOT_MERCHANT = re.compile(r'receipt|invoice|welcome|thank|tel|phone|www|http|@|date|order|table|cashier', re.I)
DATE_PATTERNS = [
    (r'\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b', 'YMD'),
    (r'\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b', 'DMY_OR_MDY'),
]
TEXT_DATE = re.compile(r'\b(\d{1,2})[\s-]([A-Za-z]{3})[a-z]*[\s,-]+(\d{4})\b|\b([A-Za-z]{3})[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b')


class OcrUnavailable(Exception):
    pass


def available() -> bool:
    return shutil.which(pytesseract.pytesseract.tesseract_cmd) is not None


def read_text(image: Image.Image) -> str:
    if not available():
        raise OcrUnavailable
    grey = ImageOps.autocontrast(ImageOps.grayscale(image))
    if grey.width < 1000:  # Tesseract wants letters about 30 pixels tall
        scale = 1000 / grey.width
        grey = grey.resize((1000, round(grey.height * scale)), Image.Resampling.LANCZOS)
    try:
        return pytesseract.image_to_string(grey, config='--psm 6', timeout=TIMEOUT_SECONDS)
    except RuntimeError:  # How pytesseract reports a timeout
        return ''


def parse_amount(text: str) -> Decimal:
    digits = re.sub(r'\D', '', text)
    return Decimal(f'{digits[:-2]}.{digits[-2:]}')


def amounts_in(line: str) -> list[Decimal]:
    return [parse_amount(m) for m in re.findall(AMOUNT, line)]


def parse(text: str, today: date) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    warnings = []
    total, certain = _total(lines)
    if total is None:
        warnings.append('No total was found.')
    elif not certain:
        warnings.append('No line says "total", so the largest amount was used.')
    when, ambiguous = _date(text, today)
    if when is None:
        warnings.append('No date was found.')
    elif ambiguous:
        warnings.append('The day and month could be the other way round.')
    items = _items(lines)
    if items and total is not None and sum(i['amount'] for i in items) > total:
        warnings.append('The items add up to more than the total.')
    return {
        'merchant': _merchant(lines), 'date': when.isoformat() if when else None,
        'total': str(total) if total is not None else None,
        'items': [{'name': i['name'], 'amount': str(i['amount'])} for i in items], 'warnings': warnings,
    }


def _total(lines) -> tuple[Decimal | None, bool]:
    for words in TOTAL_WORDS:
        found = []
        for index, line in enumerate(lines):
            if re.search(rf'\b({words})\b', line, re.I) and not NOT_TOTAL.search(line):
                # The figure is sometimes printed on the line below
                figures = amounts_in(line) or (amounts_in(lines[index + 1]) if index + 1 < len(lines) else [])
                found += figures[-1:]
        if found:
            return max(found), True
    everything = [a for line in lines for a in amounts_in(line)]
    return (max(everything), False) if everything else (None, False)


def _date(text: str, today: date) -> tuple[date | None, bool]:
    for pattern, order in DATE_PATTERNS:
        for a, b, c in re.findall(pattern, text):
            options = [(a, b, c)] if order == 'YMD' else [(c, b, a), (c, a, b)]
            valid = []
            for y, m, d in options:
                try:
                    parsed = date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d))
                except ValueError:
                    continue
                if date(2000, 1, 1) <= parsed <= today and parsed not in valid:
                    valid.append(parsed)
            if valid:
                # When both readings are possible, a receipt is most likely recent
                return max(valid), len(valid) > 1
    for match in TEXT_DATE.finditer(text):
        day, month, year = (match[1], match[2], match[3]) if match[1] else (match[5], match[4], match[6])
        try:
            parsed = datetime.strptime(f'{day} {month} {year}', '%d %b %Y').date()
        except ValueError:
            continue
        if parsed <= today:
            return parsed, False
    return None, False


def _merchant(lines) -> str:
    for line in lines[:6]:
        letters = sum(c.isalpha() for c in line)
        if letters >= 3 and letters > len(line) / 2 and not NOT_MERCHANT.search(line):
            return re.sub(r'^\W+|\W+$', '', line)[:100]
    return ''


def _items(lines) -> list[dict]:
    items = []
    for line in lines:
        if re.search(r'\btotal\b', line, re.I) or NOT_TOTAL.search(line):
            break  # Items come before the totals
        figures = amounts_in(line)
        name = re.sub(AMOUNT, '', line)
        name = re.sub(r'^[\W\d]+|[^\w)]+$', '', name).strip()
        if len(figures) >= 1 and sum(c.isalpha() for c in name) >= 3 and not NOT_ITEM.search(name):
            items.append({'name': name[:100], 'amount': figures[-1]})
    return items[:50]
