"""The arithmetic everything else relies on."""
from core import ledger
from core.money import format_money, money, percent
from core.periods import Period, comparable_previous, month_of, previous, user_today, year_of

from .base import ApiTest, Decimal, at, date


class MoneyTest(ApiTest):
    def test_money(self):
        self.assertEqual(money('1.005'), Decimal('1.01'))
        self.assertEqual(money(None), Decimal('0.00'))
        with self.assertRaises(TypeError):
            money(1.1)

    def test_percent_is_undefined_without_a_base(self):
        self.assertIsNone(percent(5, 0))
        self.assertIsNone(percent(5, -10))
        self.assertEqual(percent(1, 3), Decimal('33.3'))

    def test_format(self):
        self.assertEqual(format_money('-1234.5', 'USD'), '-$1,234.50')
        self.assertEqual(format_money('3', 'SEK'), 'SEK 3.00')


class PeriodTest(ApiTest):
    def test_running_month_is_compared_with_the_same_days(self):
        month = month_of(date(2026, 3, 10))
        self.assertEqual(comparable_previous(month, 'month', date(2026, 3, 10)), Period(date(2026, 2, 1), date(2026, 2, 10)))
        # 30 March has no counterpart in February
        self.assertEqual(comparable_previous(month, 'month', date(2026, 3, 30)), Period(date(2026, 2, 1), date(2026, 2, 28)))
        # Finished periods are compared whole
        self.assertEqual(comparable_previous(month, 'month', date(2026, 5, 1)), Period(date(2026, 2, 1), date(2026, 2, 28)))

    def test_previous(self):
        self.assertEqual(previous(year_of(date(2026, 5, 5)), 'year'), Period(date(2025, 1, 1), date(2025, 12, 31)))
        self.assertEqual(previous(Period(date(2026, 3, 1), date(2026, 3, 10)), 'custom'),
                         Period(date(2026, 2, 19), date(2026, 2, 28)))

    def test_today_depends_on_the_user(self):
        with at('2026-03-31 20:00'):
            self.assertEqual(user_today(self.user), date(2026, 3, 31))
            self.user.timezone = 'Asia/Kolkata'
            self.assertEqual(user_today(self.user), date(2026, 4, 1))
            self.user.timezone = 'America/Sao_Paulo'
            self.assertEqual(user_today(self.user), date(2026, 3, 31))


class LedgerTest(ApiTest):
    def balances(self):
        return ledger.account_balances(self.wallet)

    def test_transfers_move_money_without_being_income_or_expense(self):
        savings = self.make_account()
        self.add(1000, type='EARNING')
        self.add(300, type='TRANSFER', transfer_account=savings)
        totals = ledger.totals(self.wallet.transactions.all())
        self.assertEqual((totals.income, totals.expense), (Decimal('1000.00'), Decimal('0.00')))
        self.assertEqual(self.balances(), {self.account.pk: Decimal('700.00'), savings.pk: Decimal('300.00')})
        self.assertEqual(ledger.net_worth(self.wallet)['net_worth'], Decimal('1000.00'))

    def test_refunds_reduce_spending(self):
        self.add(100)
        self.add(30, is_refund=True)
        totals = ledger.totals(self.wallet.transactions.all())
        self.assertEqual((totals.income, totals.expense), (Decimal('0.00'), Decimal('70.00')))
        self.assertEqual(self.balances()[self.account.pk], Decimal('-70.00'))

    def test_decimals_are_exact(self):
        for _ in range(10):
            self.add('0.10')
        self.assertEqual(ledger.totals(self.wallet.transactions.all()).expense, Decimal('1.00'))

    def test_transactions_can_leave_the_balance_alone(self):
        self.add(50, update_wallet=False)
        self.assertEqual(self.balances()[self.account.pk], Decimal('0.00'))
        self.assertEqual(ledger.totals(self.wallet.transactions.all()).expense, Decimal('50.00'))

    def test_unreviewed_imports_count_for_nothing(self):
        self.add(50, type=None, imported=True)
        self.assertEqual(ledger.totals(self.wallet.transactions.all()).expense, 0)
        self.assertEqual(self.balances()[self.account.pk], 0)

    def test_setting_a_balance_is_not_income(self):
        self.add('12.34')
        for target in ('500', '0', '-20.5'):
            ledger.set_balance(self.account, target)
            self.assertEqual(self.balances()[self.account.pk], Decimal(target))
        self.assertEqual(ledger.totals(self.wallet.transactions.all()).income, 0)

    def test_net_worth_with_debts(self):
        self.make_account('Card', 'CREDIT_CARD', '-200')
        self.make_account('House', 'PROPERTY', '1000')
        ledger.set_balance(self.account, '-50')  # An overdraft is a debt too
        self.assertEqual(ledger.net_worth(self.wallet), {
            'total_balance': Decimal('-50.00'), 'assets': Decimal('1000.00'), 'liabilities': Decimal('250.00'),
            'net_worth': Decimal('750.00')})

    def test_categories_roll_up_and_include_uncategorised(self):
        food = self.category('Food')
        lunch = self.category('Lunch', parent=food)
        self.add(10, label=food)
        self.add(20, label=lunch)
        self.add(10)
        rows = ledger.spending_by_category(self.wallet.transactions.all())
        self.assertEqual([(r['name'], r['total'], r['share']) for r in rows],
                         [('Food', Decimal('30.00'), Decimal('75.0')), ('Uncategorised', Decimal('10.00'), Decimal('25.0'))])
        self.assertEqual(rows[0]['children'][0]['name'], 'Lunch')

    def test_savings_rate_without_income(self):
        self.add(10)
        self.assertIsNone(ledger.totals(self.wallet.transactions.all()).savings_rate)
