import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font

COLUMNS = ['Date', 'Title', 'Type', 'Amount', 'Category', 'Account', 'Transfer to', 'Payment method', 'Refund',
           'Affects balance', 'Notes']
TYPE_NAMES = {'EXPENSE': 'Expense', 'EARNING': 'Income', 'TRANSFER': 'Transfer', None: ''}
FORMULA_START = ('=', '+', '-', '@', '\t', '\r')


def safe_text(value: str) -> str:
    """
    Spreadsheets run text that starts like a formula, and titles can come from
    imported files. The leading apostrophe makes them show it as text.
    """
    return f"'{value}" if value.startswith(FORMULA_START) else value


def rows(transactions):
    for t in transactions.iterator(chunk_size=1000):
        category = ''
        if t.label:
            category = f'{t.label.parent.name} > {t.label.name}' if t.label.parent else t.label.name
        yield [
            t.date, safe_text(t.title), TYPE_NAMES[t.type], t.value, safe_text(category), safe_text(t.account.name),
            safe_text(t.transfer_account.name) if t.transfer_account else '', t.get_payment_method_display(),
            'yes' if t.is_refund else '', 'yes' if t.update_wallet else 'no', safe_text(t.notes),
        ]


def to_csv(transactions) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    writer.writerows(rows(transactions))
    return buffer.getvalue().encode('utf-8-sig')  # The BOM is what makes Excel read UTF-8


def add_sheet(book: Workbook, title: str, header: list[str], body, widths=()):
    sheet = book.create_sheet(title)
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in body:
        sheet.append(row)
    sheet.freeze_panes = 'A2'
    for index, width in enumerate(widths):
        sheet.column_dimensions[chr(ord('A') + index)].width = width
    return sheet


def add_transactions_sheet(book, transactions):
    sheet = add_sheet(book, 'Transactions', COLUMNS, rows(transactions), (12, 36, 10, 14, 24, 20, 20, 16, 8, 14, 40))
    for cell in sheet['D'][1:]:
        cell.number_format = '#,##0.00'


def book_bytes(book: Workbook) -> bytes:
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def to_xlsx(transactions) -> bytes:
    book = Workbook()
    book.remove(book.active)
    add_transactions_sheet(book, transactions)
    return book_bytes(book)
