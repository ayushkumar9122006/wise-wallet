from io import BytesIO

import numpy as np
from openpyxl import load_workbook

from analytics.forecasting import forecast_series
from analytics.services import complete_months

from .base import ApiTest, Decimal, date


def months_from(year, month, count):
    return [date(year + (month - 1 + n) // 12, (month - 1 + n) % 12 + 1, 1) for n in range(count)]


class DashboardTest(ApiTest):
    def test_empty_account(self):
        data = self.get('/dashboard/')
        self.assertFalse(data['has_data'])
        self.assertEqual((data['total_balance'], data['totals']['savings_rate'], data['categories']), ('0.00', None, []))
        self.assertEqual({h['status'] for h in data['health']}, {'UNKNOWN'})
        for path in ('/analytics/insights/', '/analytics/unusual/', '/analytics/trends/', '/analytics/forecast/', '/reports/'):
            self.get(path)

    def test_figures_and_fair_comparison(self):
        self.add(2000, '2026-03-01', type='EARNING')
        self.add(500, '2026-03-02', label='Food')
        self.add(400, '2026-02-02')
        self.add(999, '2026-02-20')  # After the 15th: not part of a fair comparison yet
        data = self.get('/dashboard/')
        self.assertEqual(data['totals'], {'income': '2000.00', 'expense': '500.00', 'net': '1500.00', 'savings_rate': '75.0'})
        self.assertEqual(data['comparison']['expense'], {'previous': '400.00', 'difference': '100.00', 'percent': '25.0'})
        self.assertTrue(data['compared_with']['partial'])
        self.assertEqual(data['compared_with']['end'], '2026-02-15')
        self.assertEqual(len(data['cash_flow']['points']), 31)
        self.assertEqual(sum(Decimal(p['expense']) for p in data['cash_flow']['points']), 500)

    def test_periods(self):
        self.add(10, '2025-07-04')
        for query, unit, points in [('period=year&date=2025-05-05', 'month', 12), ('period=quarter&date=2025-08-01', 'week', 14),
                                    ('period=week', 'day', 7), ('start=2025-07-01&end=2025-07-10', 'day', 10)]:
            with self.subTest(query=query):
                flow = self.get(f'/dashboard/?{query}')['cash_flow']
                self.assertEqual((flow['unit'], len(flow['points'])), (unit, points))

    def test_bad_periods(self):
        for query in ['period=decade', 'date=2026-02-30', 'start=2026-01-01', 'start=2026-02-01&end=2026-01-01',
                      'date=9999-12-31', 'date=0001-01-01', 'start=1900-01-01&end=1900-02-01']:
            with self.subTest(query=query):
                self.get(f'/dashboard/?{query}', 400)
                self.get(f'/reports/?{query}', 400)

    def test_health(self):
        self.add(1000, '2026-02-01', type='EARNING')
        self.add(700, '2026-02-03')
        health = {h['key']: (h['value'], h['status']) for h in self.get('/dashboard/')['health']}
        self.assertEqual(health['savings_rate'], ('30.0', 'GOOD'))
        self.assertEqual(health['emergency_cover'], ('0.4', 'POOR'))
        self.assertEqual(health['debt_ratio'], ('0.0', 'GOOD'))


class AnalyticsTest(ApiTest):
    def test_a_partial_first_month_is_not_used(self):
        self.add(1, '2025-12-20')
        self.assertEqual([m.start.month for m in complete_months(self.wallet, date(2026, 3, 15), 12)], [1, 2])

    def test_unusual_transactions(self):
        for day in range(1, 11):
            self.add(20 + day % 3, f'2026-03-{day:02}', label='Food')
        big = self.add(300, '2026-03-11', label='Food', title='Banquet')
        self.add(26, '2026-03-12', label='Food')
        found = self.get('/analytics/unusual/')
        self.assertEqual([f['transaction_id'] for f in found], [big.pk])

    def test_little_history_flags_nothing(self):
        for day in range(1, 5):
            self.add(10, f'2026-03-{day:02}', label='Food')
        self.add(900, '2026-03-11', label='Food')
        self.assertEqual(self.get('/analytics/unusual/'), [])

    def test_trends(self):
        for month, amount in [('2025-11', 100), ('2025-12', 100), ('2026-01', 150), ('2026-02', 250)]:
            self.add(amount, f'{month}-01', label='Food')
        self.add(60, '2025-12-02', label='Fun')
        data = self.get('/analytics/trends/')
        rows = {c['name']: (c['previous_average'], c['average'], c['percent']) for c in data['categories']}
        self.assertEqual(rows, {'Food': ('100.00', '200.00', '100.0'), 'Fun': ('30.00', '0.00', '-100.0')})
        self.assertEqual(len(data['weekdays']), 7)

    def test_insights(self):
        self.add(100, '2026-02-02', label='Food')
        self.add(200, '2026-03-02', label='Food')
        self.add(50, '2026-03-01', type='EARNING')
        self.post('/budgets/', {'name': 'All', 'amount': '150', 'period': 'MONTHLY', 'start_date': '2026-03-01'})
        keys = [i['key'].rsplit('-', 1)[0] for i in self.get('/analytics/insights/')]
        self.assertEqual(keys, ['budget', 'negative', 'category'])


class ForecastTest(ApiTest):
    def test_needs_history(self):
        self.add(10, '2026-01-01')
        self.assertEqual(self.get('/analytics/forecast/'), {'available': False, 'months_of_data': 2, 'months_needed': 4})

    def test_constant_spending(self):
        for month in ('2025-10', '2025-11', '2025-12', '2026-01', '2026-02'):
            self.add(1000, f'{month}-01', type='EARNING')
            self.add(600, f'{month}-05')
        data = self.get('/analytics/forecast/')
        self.assertEqual([p['month'] for p in data['expense']['points']], ['2026-03-01', '2026-04-01', '2026-05-01'])
        self.assertEqual(data['expense']['points'][0]['predicted'], '600.00')
        self.assertEqual(data['savings'][0]['predicted'], '400.00')
        self.assertIsNone(data['expense']['points'][0]['low'])  # Too few tests to claim a range

    def test_a_model_is_used_only_when_it_predicts_better(self):
        months = months_from(2023, 1, 36)
        seasonal = [Decimal(str(round(1000 + 20 * n + 400 * float(np.sin(2 * np.pi * d.month / 12)), 2)))
                    for n, d in enumerate(months)]
        self.assertEqual(forecast_series(seasonal, months, months_from(2026, 1, 1))['method'], 'REGRESSION')
        noise = np.random.default_rng(1).normal(1000, 100, 36)
        flat = forecast_series([Decimal(str(round(v, 2))) for v in noise], months, months_from(2026, 1, 1))
        self.assertNotEqual(flat['method'], 'REGRESSION')
        self.assertLess(flat['points'][0]['low'], flat['points'][0]['predicted'])
        # Short histories never use it
        self.assertNotEqual(forecast_series(seasonal[:12], months[:12], months[12:13])['method'], 'REGRESSION')

    def test_never_negative(self):
        months = months_from(2025, 1, 8)
        values = [Decimal(v) for v in (800, 700, 600, 500, 400, 300, 200, 0)]
        for point in forecast_series(values, months, months_from(2025, 9, 3))['points']:
            self.assertGreaterEqual(min(point['predicted'], point['low'] or 0), 0)


class ReportTest(ApiTest):
    def test_report_agrees_with_dashboard(self):
        self.add(1000, type='EARNING', label='Salary')
        self.add(300, label='Food')
        self.add(20, '2026-02-03', label='Food')
        report, dashboard = self.get('/reports/'), self.get('/dashboard/')
        self.assertEqual(report['totals'], dashboard['totals'])
        self.assertEqual(report['categories'][0]['difference'], '280.00')
        self.assertEqual(report['daily_average'], '20.00')
        self.assertEqual(report['income_sources'][0]['name'], 'Salary')

    def test_workbook(self):
        self.add('300.50', label='Food')
        book = load_workbook(BytesIO(self.get('/reports/export/').content))
        self.assertEqual(book.sheetnames, ['Summary', 'Categories', 'Transactions'])
        self.assertEqual(list(book['Summary'].values)[2][1], 300.5)
