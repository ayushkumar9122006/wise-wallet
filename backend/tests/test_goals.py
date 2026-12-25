from .base import ApiTest


class GoalTest(ApiTest):
    def goal(self, **changes):
        return self.post('/goals/', {'name': 'Trip', 'target_amount': '1000', 'kind': 'VACATION', **changes})

    def contribute(self, goal, amount, day='2026-03-01', status=201):
        return self.post(f'/goals/{goal["id"]}/contributions/', {'amount': amount, 'date': day}, status)

    def test_a_planned_contribution_is_not_money_saved(self):
        goal = self.goal(monthly_contribution='250')
        self.assertEqual((goal['status']['saved'], goal['status']['percent']), ('0.00', '0.0'))
        self.assertEqual((goal['status']['estimated_date'], goal['status']['estimate_basis']), ('2026-07-15', 'PLANNED'))

    def test_estimate_prefers_the_actual_pace(self):
        goal = self.goal(monthly_contribution='900', target_date='2026-06-01')
        self.contribute(goal, '100', '2025-12-20')
        self.contribute(goal, '100', '2026-01-20')
        status = self.contribute(goal, '100', '2026-02-20')['status']
        self.assertEqual((status['estimate_basis'], status['saved'], status['on_track']), ('ACTUAL', '300.00', False))
        self.assertIsNotNone(status['required_monthly'])

    def test_completion(self):
        goal = self.goal()
        self.contribute(goal, '999.99')
        self.assertFalse(self.get(f'/goals/{goal["id"]}/')['status']['completed'])
        status = self.contribute(goal, '0.01')['status']
        self.assertEqual((status['completed'], status['remaining'], status['estimated_date']), (True, '0.00', None))

    def test_withdrawals_cannot_go_below_zero(self):
        goal = self.goal()
        self.contribute(goal, '50')
        self.contribute(goal, '-50.01', status=400)
        self.contribute(goal, '-20')
        first = self.get(f'/goals/{goal["id"]}/contributions/')[-1]
        self.delete(f'/goals/{goal["id"]}/contributions/{first["id"]}/', 400)

    def test_contributions_do_not_change_balances(self):
        self.contribute(self.goal(), '50')
        self.assertEqual(self.get('/accounts/')[0]['balance'], '0.00')

    def test_validation(self):
        goal = self.goal()
        self.contribute(goal, '0', status=400)
        self.contribute(goal, '5', '2026-03-16', status=400)
        self.post('/goals/', {'name': 'x', 'target_amount': '0'}, 400)

    def test_emergency_fund(self):
        self.assertIsNone(self.get('/goals/emergency-fund/')['monthly_expenses'])
        self.add(300, '2026-01-02')
        self.add(500, '2026-02-02')
        data = self.get('/goals/emergency-fund/')
        self.assertEqual((data['monthly_expenses'], data['targets'][0]), ('400.00', {'months': 3, 'amount': '1200.00'}))
