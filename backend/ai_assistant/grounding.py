"""
Checks that the figures in a model's text were computed by us.

Models can miscalculate or misremember. A wrong amount in a finance app is worse
than a plainer answer, so an unsupported figure rejects the whole text.
"""
import re
from decimal import Decimal

_NUMBER = r'\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?'
_FIGURE = re.compile(
    rf'(?P<currency>[$€£₹¥]|\b[A-Z]{{3}}\s)?\s?(?P<number>{_NUMBER})\s?(?P<scale>[kKmM]\b)?(?P<percent>\s?%|\s?percent\b)?')


def _figures(text: str):
    """(value, how far off rounding could make it, is a percentage, has a currency)"""
    for match in _FIGURE.finditer(text):
        value = Decimal(match['number'].replace(',', ''))
        rounding = Decimal(1).scaleb(value.as_tuple().exponent) / 2
        scale = {'k': 1000, 'm': 1_000_000}.get((match['scale'] or '').lower(), 1)
        yield value * scale, rounding * scale, bool(match['percent']), bool(match['currency'])


def known_figures(facts: list[dict]) -> set[Decimal]:
    known = set()
    for fact in facts:
        texts = [fact['title'], fact['subtitle'], fact['note']]
        for row in fact['rows']:
            texts += [row['label'], row['hint'], row['value'] or '']
        for text in texts:
            known.update(value for value, *_ in _figures(text))
    return known


def _supported(value: Decimal, rounding: Decimal, known: set[Decimal]) -> bool:
    # "612" and "0.6k" may stand for 612.40, but "612.90" may not
    return any(abs(value - k) <= rounding for k in known)


def unsupported(text: str, facts: list[dict], question: str = '', *, advice=False) -> list[str]:
    """
    Figures in ``text`` found neither in the facts nor in the user's own question.

    Bare small numbers ("the last 3 months") are not claims about money. In advice
    a percentage is allowed too: "cut this by 10%" is an idea, not a statement of fact.
    """
    known = known_figures(facts) | {value for value, *_ in _figures(question)}
    problems = []
    for value, rounding, is_percent, has_currency in _figures(text):
        if is_percent and advice:
            continue
        is_claim = has_currency or is_percent or rounding > 1 or value != value.to_integral_value() or value >= 100
        is_year = not has_currency and not is_percent and 1990 <= value <= 2100 and value == value.to_integral_value()
        if is_claim and not is_year and not _supported(value, rounding, known):
            problems.append(str(value))
    return problems
