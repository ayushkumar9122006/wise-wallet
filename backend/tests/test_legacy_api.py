"""The original /api/ endpoints keep their shapes for clients that still use them."""
from django.test import TestCase, override_settings

from .base import PASSWORD, ApiTest


class LegacyApiTest(ApiTest):
    def api(self, method, path, data=None, status=200, **kwargs):
        response = getattr(self.client, method)(f'/api{path}', data, **{'format': 'json', **kwargs})
        self.assertEqual(response.status_code, status, getattr(response, 'data', ''))
        return response.json()

    def test_session(self):
        self.client.force_authenticate(None)
        self.api('post', '/register/', {'firstName': 'Bo', 'lastName': '', 'email': 'bo@example.com', 'password': PASSWORD})
        self.assertEqual(set(self.api('post', '/token/', {'email': 'bo@example.com', 'password': PASSWORD})), {'access'})
        self.assertEqual(set(self.api('post', '/token/refresh/')), {'access_token'})
        self.client.cookies.clear()
        self.api('post', '/token/refresh/', status=403)

    def test_wallet(self):
        self.add(100, type='EARNING')
        self.add(30)
        self.add(500, '2025-03-10')  # The original summed March of every year
        data = self.api('get', '/wallet/')
        self.assertEqual((data['current_amount'], data['monthly_earnings'], data['monthly_expenses']),
                         ('-430.00', '100.00', '30.00'))
        self.api('put', '/wallet/', 99.5)
        self.assertEqual(self.api('get', '/wallet/')['current_amount'], '99.50')
        for bad in ('NaN', 'abc', ''):
            self.api('put', '/wallet/', bad, 422)

    def test_transactions(self):
        label = self.category('Food')
        self.api('post', '/transaction/', {'title': 'Rice', 'type': 'EXPENSE', 'value': 12.5, 'date': '2026-03-10T10:00:00Z',
                                           'label': {'id': label.pk}, 'updateWallet': True})
        row = self.api('get', '/transactions/?limit=5')[0]
        self.assertEqual((row['value'], row['date'], row['label']['name']), ('12.50', '03-10-2026', 'Food'))
        daily = self.api('get', '/transactions/?chart_type=1&start_date=2026-03-09&end_date=2026-03-10')
        self.assertEqual([d['date'] for d in daily], ['03-09-2026', '03-10-2026'])
        self.assertEqual(self.api('get', '/transactions/?chart_type=2')[0]['label_name'], 'Food')
        self.api('get', '/transactions/?limit=x', status=400)
        self.api('delete', f'/transaction/{row["id"]}')
        self.assertFalse(self.api('delete', f'/transaction/{row["id"]}', status=404)['success'])

    def test_labels_and_plans(self):
        self.api('post', '/label/', {'name': 'New', 'color': '#ffffff'})
        pk = next(x['id'] for x in self.api('get', '/labels/') if x['name'] == 'New')
        self.api('delete', f'/label/{pk}')
        self.assertEqual(self.api('get', '/savingplans/'), [])


class PlatformTest(TestCase):
    def test_health_and_docs(self):
        self.assertEqual(self.client.get('/api/health/').status_code, 200)
        self.assertEqual(self.client.get('/api/schema/').status_code, 200)
        self.assertEqual(self.client.get('/api/docs/').status_code, 200)

    @override_settings(DEBUG=False)
    def test_security_headers(self):
        response = self.client.get('/api/health/')
        self.assertEqual((response['X-Frame-Options'], response['X-Content-Type-Options']), ('DENY', 'nosniff'))
        self.assertNotIn('Access-Control-Allow-Origin', self.client.get('/api/health/', headers={'origin': 'https://evil.example'}))
