"""One user must never see, change or refer to another's data."""
from ai_assistant.models import ChatConversation
from budgets.models import Budget
from hubModels.models import RecurringTransaction, SavingPlan
from notifications.models import Notification
from receipts.models import Receipt

from .base import ApiTest, date


class IsolationTest(ApiTest):
    def setUp(self):
        super().setUp()
        self.other = self.make_user('bo@example.com')
        wallet = self.other.get_wallet()
        self.theirs = self.add(4321, '2026-03-10', title='Private purchase', label='Secret category', wallet=wallet)
        self.add(4321, '2026-02-02', type='EARNING', wallet=wallet)
        self.objects = {
            'accounts': wallet.default_account, 'categories': self.theirs.label, 'transactions': self.theirs,
            'recurring': RecurringTransaction.objects.create(
                wallet=wallet, title='Private', type='EXPENSE', value=4321, account=wallet.default_account,
                frequency='MONTHLY', start_date=date(2026, 3, 20), next_date=date(2026, 3, 20)),
            'budgets': Budget.objects.create(wallet=wallet, name='Private', amount=4321, start_date=date(2026, 3, 1)),
            'goals': SavingPlan.objects.create(wallet=wallet, title='Private', amount=4321),
            'receipts': Receipt.objects.create(wallet=wallet, original_name='private.jpg'),
            'assistant': ChatConversation.objects.create(user=self.other, title='Private'),
            'notifications': Notification.objects.create(user=self.other, kind='GOAL', title='Private', dedupe_key='x'),
        }

    def test_nothing_of_theirs_appears_anywhere(self):
        for path in ['accounts', 'categories', 'transactions', 'transactions/export', 'recurring', 'recurring/upcoming',
                     'budgets', 'budgets/recommendations', 'goals', 'goals/emergency-fund', 'receipts', 'assistant',
                     'notifications', 'dashboard', 'analytics/insights', 'analytics/trends', 'analytics/forecast',
                     'analytics/unusual', 'reports']:
            with self.subTest(path=path):
                data = self.get(f'/{path}/')
                text = str(data.content if hasattr(data, 'content') else data)
                for private in ('4321', 'Private', 'Secret', 'private.jpg'):
                    self.assertNotIn(private, text)

    def test_their_objects_cannot_be_opened_changed_or_deleted(self):
        for name, obj in self.objects.items():
            for method in ('get', 'patch', 'delete'):
                with self.subTest(name=name, method=method):
                    response = getattr(self.client, method)(f'/api/v1/{name}/{obj.pk}/', {}, format='json')
                    self.assertIn(response.status_code, (404, 405))
            self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists())

    def test_actions_on_their_objects(self):
        for name, action in [('accounts', 'set-balance'), ('recurring', 'pause'), ('recurring', 'resume'),
                             ('goals', 'contributions'), ('receipts', 'confirm'), ('notifications', 'read')]:
            with self.subTest(name=name, action=action):
                self.post(f'/{name}/{self.objects[name].pk}/{action}/', {'balance': '1', 'amount': '1', 'date': '2026-03-01'}, 404)
        self.get(f'/receipts/{self.objects["receipts"].pk}/image/', 404)

    def test_their_ids_are_not_accepted_as_references(self):
        account, category = self.objects['accounts'].pk, self.objects['categories'].pk
        entry = {'title': 'x', 'type': 'EXPENSE', 'amount': '1', 'date': '2026-03-01'}
        schedule = {**entry, 'frequency': 'MONTHLY', 'start_date': '2026-03-01'}
        for path, data, field in [
            ('transactions', {**entry, 'account': account}, 'account'), ('transactions', {**entry, 'category': category}, 'category'),
            ('transactions', {**entry, 'type': 'TRANSFER', 'transfer_account': account}, 'transfer_account'),
            ('recurring', {**schedule, 'account': account}, 'account'), ('recurring', {**schedule, 'category': category}, 'category'),
            ('budgets', {'name': 'x', 'amount': '1', 'start_date': '2026-03-01', 'category': category}, 'category'),
            ('categories', {'name': 'x', 'color': '#000000', 'parent': category}, 'parent'),
        ]:
            with self.subTest(path=path, field=field):
                errors = self.post(f'/{path}/', data, 400)['errors']
                self.assertIn('does not exist', errors[field][0])

    def test_ownership_cannot_be_set_from_the_request(self):
        entry = {'title': 'x', 'type': 'EXPENSE', 'amount': '1', 'date': '2026-03-01', 'wallet': self.other.wallet.pk}
        self.post('/transactions/', entry)
        self.assertEqual(self.other.wallet.transactions.count(), 2)

    def test_their_conversation_cannot_be_continued(self):
        self.post('/assistant/ask/', {'question': 'Hello', 'conversation': self.objects['assistant'].pk}, 400)
        self.post('/assistant/clear/', status=200)
        self.assertTrue(ChatConversation.objects.filter(user=self.other).exists())
