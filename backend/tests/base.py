from datetime import UTC, date, datetime
from decimal import Decimal
from unittest import mock

from django.core.cache import cache
from rest_framework.test import APITestCase

from hubModels.models import Account, CustomLabel, HubUser, Transaction

PASSWORD = 'correct-horse-battery'
V1 = '/api/v1'


def at(moment: str):
    """Pretend it is this UTC time wherever the app asks what day it is."""
    now = datetime.fromisoformat(moment).replace(tzinfo=UTC)
    return mock.patch('core.periods.timezone', **{'now.return_value': now})


class ApiTest(APITestCase):
    """A signed-in user on 15 March 2026, with a second user whose data must stay out of reach."""
    NOW = '2026-03-15 12:00'

    def setUp(self):
        cache.clear()  # Rate limits
        clock = at(self.NOW)
        clock.start()
        self.addCleanup(clock.stop)
        self.user = self.make_user('ana@example.com')
        self.wallet = self.user.get_wallet()
        self.account = self.wallet.default_account
        self.client.force_authenticate(self.user)

    def make_user(self, email, **fields):
        return HubUser.objects.create_user(email=email, password=PASSWORD, first_name='Ana', last_name='Lima', **fields)

    def add(self, value, day='2026-03-10', type='EXPENSE', title='Thing', label=None, wallet=None, **fields):
        wallet = wallet or self.wallet
        if isinstance(label, str):
            label = self.category(label, wallet)
        fields.setdefault('account', wallet.default_account)
        fields.setdefault('update_wallet', True)
        return Transaction.objects.create(wallet=wallet, title=title, value=Decimal(str(value)), type=type,
                                          date=date.fromisoformat(day), label=label, **fields)

    def category(self, name, wallet=None, **fields):
        fields.setdefault('color', '#123456')
        return (wallet or self.wallet).labels.get_or_create(name=name, defaults=fields)[0]

    def make_account(self, name='Savings', kind='SAVINGS', opening='0', wallet=None) -> Account:
        return Account.objects.create(wallet=wallet or self.wallet, name=name, kind=kind, opening_balance=opening)

    def call(self, method, path, data=None, status=200, **kwargs):
        kwargs.setdefault('format', 'json')
        response = getattr(self.client, method)(f'{V1}{path}', data, **kwargs)
        self.assertEqual(response.status_code, status, getattr(response, 'data', response))
        is_json = response.get('Content-Type', '').startswith('application/json')
        return response.json() if is_json else response

    def get(self, path, status=200):
        return self.call('get', path, status=status, format=None)

    def post(self, path, data=None, status=201, **kwargs):
        return self.call('post', path, data, status, **kwargs)

    def patch(self, path, data=None, status=200):
        return self.call('patch', path, data, status)

    def delete(self, path, status=204):
        return self.call('delete', path, status=status)


__all__ = ['V1', 'PASSWORD', 'ApiTest', 'Account', 'CustomLabel', 'Decimal', 'Transaction', 'at', 'date']
