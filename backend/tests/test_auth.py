from core.models import AuditEvent
from hubModels.models import HubUser

from .base import PASSWORD, ApiTest


class AuthTest(ApiTest):
    NEW = {'email': 'Bo@Example.com', 'password': PASSWORD, 'first_name': 'Bo', 'currency': 'inr', 'timezone': 'Asia/Kolkata'}

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(None)

    def login(self, email='ana@example.com', password=PASSWORD, status=200):
        return self.post('/auth/login/', {'email': email, 'password': password}, status)

    def bearer(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_register_creates_a_ready_wallet(self):
        data = self.post('/auth/register/', self.NEW)
        self.assertEqual((data['user']['email'], data['user']['currency']), ('bo@example.com', 'INR'))
        user = HubUser.objects.get(email='bo@example.com')
        self.assertTrue(user.wallet.default_account.is_default)
        self.assertGreater(user.wallet.labels.count(), 5)
        self.assertNotIn(PASSWORD, user.password)

    def test_register_validation(self):
        for change, field in [({'password': 'a'}, 'password'), ({'password': '12345678901'}, 'password'),
                              ({'password': 'password123'}, 'password'), ({'email': 'ANA@example.com'}, 'email'),
                              ({'email': 'nope'}, 'email'), ({'currency': 'RUPEE'}, 'currency'),
                              ({'timezone': 'Mars/Base'}, 'timezone'), ({'first_name': ''}, 'first_name')]:
            with self.subTest(change=change):
                self.assertIn(field, self.post('/auth/register/', {**self.NEW, **change}, 400)['errors'])

    def test_refresh_token_is_only_in_a_protected_cookie(self):
        data = self.login()
        self.assertEqual(set(data), {'access', 'user'})
        cookie = self.client.cookies['refresh_token']
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')
        self.assertTrue(cookie['secure'])

    def test_wrong_password_and_unknown_email_look_the_same(self):
        self.assertEqual(self.login(password='wrong', status=401), self.login(email='x@example.com', status=401))
        self.assertEqual(AuditEvent.objects.filter(action='login_failed').count(), 2)

    def test_login_ignores_email_case(self):
        self.login('ANA@Example.com')

    def test_login_is_rate_limited(self):
        for _ in range(10):
            self.login(password='wrong', status=401)
        self.login(status=429)

    def test_refresh_rotates_and_old_tokens_stop_working(self):
        self.login()
        old = self.client.cookies['refresh_token'].value
        self.assertEqual(set(self.post('/auth/refresh/', status=200)), {'access'})
        self.assertNotEqual(self.client.cookies['refresh_token'].value, old)
        self.client.cookies['refresh_token'] = old
        self.post('/auth/refresh/', status=401)

    def test_logout_revokes_the_session(self):
        self.login()
        token = self.client.cookies['refresh_token'].value
        self.post('/auth/logout/', status=204)
        self.client.cookies['refresh_token'] = token
        self.post('/auth/refresh/', status=401)

    def test_changing_the_password_ends_other_sessions(self):
        other_access = self.login()['access']
        other_refresh = self.client.cookies['refresh_token'].value
        self.bearer(self.login()['access'])
        self.post('/auth/password/', {'current_password': 'no', 'new_password': 'another-long-phrase'}, 400)
        self.post('/auth/password/', {'current_password': PASSWORD, 'new_password': '123'}, 400)
        fresh = self.post('/auth/password/', {'current_password': PASSWORD, 'new_password': 'another-long-phrase'}, 200)
        self.bearer(other_access)
        self.get('/auth/me/', 401)
        self.bearer(fresh['access'])
        self.get('/auth/me/')
        self.client.credentials()
        self.client.cookies['refresh_token'] = other_refresh
        self.post('/auth/refresh/', status=401)
        self.login(status=401)

    def test_profile(self):
        self.bearer(self.login()['access'])
        self.patch('/auth/me/', {'currency': 'eur', 'email': 'new@example.com'})
        me = self.get('/auth/me/')
        self.assertEqual((me['currency'], me['email']), ('EUR', 'ana@example.com'))

    def test_deleting_the_account_needs_the_password_and_removes_everything(self):
        self.add(5, recurring=None)
        self.bearer(self.login()['access'])
        self.call('delete', '/auth/me/', {'password': 'wrong'}, 400)
        self.call('delete', '/auth/me/', {'password': PASSWORD}, 204)
        self.assertFalse(HubUser.objects.filter(email='ana@example.com').exists())
        event = AuditEvent.objects.get(action='account_deleted')
        self.assertIsNone(event.user)

    def test_everything_else_needs_a_session(self):
        for path in ['/accounts/', '/categories/', '/transactions/', '/transactions/export/', '/recurring/', '/budgets/',
                     '/goals/', '/dashboard/', '/analytics/insights/', '/analytics/trends/', '/analytics/forecast/',
                     '/analytics/unusual/', '/reports/', '/reports/export/', '/receipts/', '/assistant/',
                     '/assistant/status/', '/notifications/', '/auth/me/']:
            with self.subTest(path=path):
                self.get(path, 401)
