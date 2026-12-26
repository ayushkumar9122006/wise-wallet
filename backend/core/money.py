from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal('0.00')
CENT = Decimal('0.01')


def money(value) -> Decimal:
    """Two-decimal amount from a Decimal, int, string or None. Never from a float."""
    if isinstance(value, float):
        raise TypeError('Refusing to turn a float into money')
    return Decimal(value or 0).quantize(CENT, rounding=ROUND_HALF_UP)


def percent(part, whole) -> Decimal | None:
    """``part`` as a percentage of ``whole`` to one decimal, or None if undefined."""
    if not whole or whole <= 0:
        return None
    return (Decimal(part) / Decimal(whole) * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)


SYMBOLS = {'USD': '$', 'EUR': '€', 'GBP': '£', 'INR': '₹', 'BRL': 'R$', 'JPY': '¥', 'CAD': 'CA$', 'AUD': 'A$'}


def format_money(amount, currency: str) -> str:
    """For text written by the server: notifications, insights, assistant replies."""
    amount = money(amount)
    sign = '-' if amount < 0 else ''
    return f"{sign}{SYMBOLS.get(currency, currency + ' ')}{abs(amount):,.2f}"
