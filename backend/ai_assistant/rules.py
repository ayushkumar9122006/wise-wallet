"""
Answers without a language model. Used when no API key is configured, and
whenever the model fails or its answer does not pass validation.
"""
import re
from decimal import Decimal

from core.money import format_money

from .schemas import Reply

FOLLOW_UPS = {
    'period_summary': ['Which category costs me the most?', 'Predict my expenses next month'],
    'spending_by_category': ['Compare my spending with last month', 'How can I save more money?'],
    'category_detail': ['Am I within my budgets?', 'What are my biggest recurring expenses?'],
    'recurring_payments': ['How can I save more money?', 'Predict my expenses next month'],
    'forecast': ['What are my biggest recurring expenses?', 'Compare my spending with last month'],
    'budget_status': ['Which category costs me the most?', 'How can I save more money?'],
    'savings_goals': ['How much did I save in the last 90 days?', 'How can I save more money?'],
    'balances': ['How are my savings goals doing?', 'Give me a summary of this month'],
    'find_transactions': ['Give me a summary of this month', 'Which category costs me the most?'],
    'savings_opportunities': ['Am I within my budgets?', 'What are my biggest recurring expenses?'],
}
SUGGESTED = ['How much did I spend this month?', 'Compare my spending with last month',
             'Which category consumes most of my income?', 'How much did I save in the last 90 days?',
             'What are my biggest recurring expenses?', 'Predict my expenses next month', 'How can I save more money?']


def _period(text: str) -> str:
    if re.search(r'\b(90 days|3 months|three months|quarter)\b', text):
        return 'last_90_days'
    if re.search(r'\b(30 days|four weeks)\b', text):
        return 'last_30_days'
    if re.search(r'\b(12 months|past year|last year)\b', text):
        return 'last_12_months'
    if re.search(r'\bthis year\b|\byear\b', text):
        return 'this_year'
    if 'last month' in text and not re.search(r'compar|versus|\bvs\b|than|against', text):
        return 'last_month'
    return 'this_month'


def choose_tool(question: str, toolbox) -> tuple[str, dict] | None:
    text = question.lower()
    period = _period(text)

    def has(pattern):
        return re.search(pattern, text) is not None

    if has(r'predict|forecast|next month|expect to spend'):
        return 'forecast', {}
    if has(r'recurring|subscription|regular payment|bills?\b|upcoming'):
        return 'recurring_payments', {}
    if has(r'(how|where|ways?).*(save|cut|reduce)|save more|tips|advice'):
        # "How much did I save" is a fact, not a request for ideas
        if not has(r'how much'):
            return 'savings_opportunities', {}
    if has(r'\bgoals?\b|saving for'):
        return 'savings_goals', {}
    # A category by name, before the generic wording. Longest first, so "Eating out" beats "Eat"
    names = sorted(toolbox.wallet.labels.values_list('name', flat=True), key=len, reverse=True)
    named = next((n for n in names if re.search(rf'\b{re.escape(n.lower())}\b', text)), None)
    if named is None and has(r'\bfood\b'):
        by_name = {n.lower(): n for n in names}
        named = by_name.get('groceries') or by_name.get('eating out')
    if named:
        return 'category_detail', {'category': named, 'period': period}
    if has(r'budgets?\b|overspen'):
        return 'budget_status', {}
    if has(r'net worth|balance|accounts?\b|how much (money )?do i have|assets|debt|\bowe\b'):
        return 'balances', {}
    if has(r'categor|where.*(money|spend)|most of my|biggest expense'):
        return 'spending_by_category', {'period': period}
    if has(r'spen[dt]|expens|sav(e|ed|ing)|summary|income|earn|compare|how much|how am i'):
        return 'period_summary', {'period': period}
    return None


def describe(tool: str, fact: dict, currency: str) -> str:
    """A sentence or two taken straight from the computed card."""
    if fact['note'] and not fact['rows']:
        return fact['note']
    values = {r['label']: r['value'] for r in fact['rows']}
    first = fact['rows'][0] if fact['rows'] else None

    def fmt(label_or_value):
        return format_money(Decimal(values.get(label_or_value, label_or_value)), currency)

    if tool == 'period_summary':
        text = f'{fact["title"]} you spent {fmt("Expenses")} and earned {fmt("Income")}, '
        net = Decimal(values['Net savings'])
        text += f'saving {fmt("Net savings")}.' if net >= 0 else f'so you are {format_money(-net, currency)} short.'
        change = Decimal(values['Difference in expenses'])
        if change and values['Change in expenses'] is not None:
            versus = next(k for k in values if k.startswith('Expenses, ')).removeprefix('Expenses, ')
            text += (f' That is {format_money(abs(change), currency)} {"more" if change > 0 else "less"} spending '
                     f'than {"at the " + versus if versus.startswith("same") else versus}.')
        return text
    if tool == 'spending_by_category':
        return f'{first["label"]} is your largest category at {fmt(first["value"])} ({first["hint"]}).'
    if tool == 'category_detail':
        text = f'You spent {fmt("Spent")} in this category.'
        if 'Usual per month' in values:
            text += f' You usually spend {fmt("Usual per month")} in a whole month.'
        return text
    if tool == 'recurring_payments':
        return (f'{first["label"]} is your largest at {fmt(first["value"])} a month. '
                f'Together your recurring payments cost {fmt("Total per month")} a month.')
    if tool == 'forecast':
        return (f'Next month you are likely to spend about {fmt("Expenses next month")}. {fact["note"]}')
    if tool == 'budget_status':
        return 'This is how your budgets stand, with the most used first.'
    if tool == 'savings_goals':
        return 'This is how your savings goals are progressing.'
    if tool == 'balances':
        return f'You have {fmt("Available balance")} available, and a net worth of {fmt("Net worth")}.'
    if tool == 'savings_opportunities':
        return 'These are the places where a change would make the most difference.'
    return 'This is what I found.'


HELP = ('I can answer questions about your spending, categories, budgets, recurring payments, savings goals, '
        'balances and forecasts. Try one of the questions below.')


def answer(question: str, toolbox) -> tuple[Reply, list[dict]]:
    choice = choose_tool(question, toolbox)
    if choice is None:
        return Reply(answer=HELP, suggestions=[], follow_ups=SUGGESTED[:3]), []
    tool, arguments = choice
    fact = toolbox.call(tool, arguments)
    return Reply(answer=describe(tool, fact, toolbox.user.currency), suggestions=[],
                 follow_ups=FOLLOW_UPS[tool]), [fact]
