from budgets.services import round_up, statuses

from .base import ApiTest, Decimal, date


class BudgetTest(ApiTest):
    def budget(self, **changes):
        data = {'name': 'Food', 'amount': '100', 'period': 'MONTHLY', 'start_date': '2026-03-01', **changes}
        return self.post('/budgets/', data)

    def status(self, pk):
        return next(b for b in self.get('/budgets/') if b['id'] == pk)['status']

    def test_states_at_each_threshold(self):
        pk = self.budget()['id']
        for amount, spent, state in [(0, '0.00', 'OK'), ('69.99', '69.99', 'OK'), ('0.01', '70.00', 'WARNING'),
                                     (20, '90.00', 'CRITICAL'), (10, '100.00', 'CRITICAL'), ('0.01', '100.01', 'EXCEEDED')]:
            if amount:
                self.add(amount)
            status = self.status(pk)
            with self.subTest(spent=spent):
                self.assertEqual((status['spent'], status['state']), (spent, state))
        self.assertEqual((status['remaining'], status['per_day_left']), ('-0.01', '0.00'))

    def test_counts_only_matching_expenses(self):
        food = self.category('Food')
        pk = self.budget(category=food.pk)['id']
        self.add(10, label=food)
        self.add(5, label=self.category('Lunch', parent=food))
        self.add(3, label=food, is_refund=True)
        self.add(99)
        self.add(99, '2026-02-28', label=food)
        self.add(99, '2026-04-01', label=food)
        self.add(99, type='EARNING', label=food)
        self.add(99, type='TRANSFER', transfer_account=self.make_account())
        self.assertEqual(self.status(pk)['spent'], '12.00')

    def test_rollover_carries_savings_but_not_debts(self):
        pk = self.budget(start_date='2025-12-10', rollover=True)['id']
        self.add(40, '2025-12-20')   # 60 left
        self.add(170, '2026-01-10')  # 10 over 160: starts again from nothing
        self.add(75, '2026-02-10')   # 25 left
        status = self.status(pk)
        self.assertEqual((status['carried_over'], status['limit']), ('25.00', '125.00'))
        self.patch(f'/budgets/{pk}/', {'rollover': False})
        self.assertEqual(self.status(pk)['limit'], '100.00')

    def test_periods(self):
        weekly = self.budget(period='WEEKLY')['status']
        self.assertEqual((weekly['period_start'], weekly['period_end'], weekly['days_left']), ('2026-03-09', '2026-03-15', 1))
        trip = self.budget(period='CUSTOM', start_date='2026-03-20', end_date='2026-03-25')['status']
        self.assertEqual((trip['state'], trip['days_left']), ('UPCOMING', 6))
        self.assertEqual(self.budget(period='CUSTOM', start_date='2026-01-20', end_date='2026-01-25')['status']['state'], 'ENDED')

    def test_validation(self):
        for change in [{'amount': '0'}, {'period': 'CUSTOM'}, {'end_date': '2026-01-01'},
                       {'period': 'CUSTOM', 'end_date': '2026-04-01', 'rollover': True},
                       {'category': self.category('Salary').pk}]:
            with self.subTest(change=change):
                self.post('/budgets/', {'name': 'x', 'amount': '5', 'period': 'MONTHLY', 'start_date': '2026-03-01',
                                        **change}, 400)

    def test_queries_do_not_grow_with_budgets(self):
        for n in range(6):
            self.budget(name=f'b{n}', category=self.category(f'c{n}').pk)
        with self.assertNumQueries(2):
            self.assertEqual(len(statuses(self.wallet, date(2026, 3, 15))), 6)

    def test_recommendations(self):
        self.assertEqual(self.get('/budgets/recommendations/')['items'], [])
        food, fun = self.category('Food'), self.category('Fun')
        for month in ('01', '02'):
            self.add(230, f'2026-{month}-01', label=food)
            self.add(50, f'2026-{month}-05', label=fun)
        self.budget(category=fun.pk, amount='50')
        items = self.get('/budgets/recommendations/')['items']
        self.assertEqual([(i['category_name'], i['average'], i['suggested'], i['reason']) for i in items],
                         [('Food', '230.00', '230.00', 'NEW')])

    def test_round_up(self):
        for amount, expected in [('1234', '1300'), ('231', '240'), ('7.2', '8'), ('0.4', '1'), ('0', '0')]:
            self.assertEqual(round_up(Decimal(amount)), Decimal(expected))
