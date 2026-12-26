"""Data written by the original version must survive the upgrade, and the way back."""
from datetime import date
from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.models import Sum
from django.test import TransactionTestCase

BEFORE = ('hubModels', '0012_alter_transaction_recurrency')


class UpgradeTest(TransactionTestCase):
    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate(target)
        return MigrationExecutor(connection).loader.project_state(target).apps

    def test_round_trip(self):
        latest = list(MigrationExecutor(connection).loader.graph.leaf_nodes())
        self.addCleanup(self.migrate, latest)
        apps = self.migrate([BEFORE])
        user = apps.get_model('hubModels', 'HubUser').objects.create(email='u1@example.com', password='x')
        wallet = apps.get_model('hubModels', 'Wallet').objects.create(user=user, current_amount=Decimal('1234.56'))
        second = apps.get_model('hubModels', 'Wallet').objects.create(user=user, current_amount=Decimal('5.00'))
        label = apps.get_model('hubModels', 'CustomLabel').objects.create(wallet=second, name='Food', color='#ff0000')
        old = apps.get_model('hubModels', 'Transaction')

        def add(value, type='EXPENSE', wallet=wallet, **fields):
            return old.objects.create(wallet=wallet, title='t', value=Decimal(value), type=type, date=date(2024, 3, 31), **fields)
        add('100.10', update_wallet=True)
        add('500', 'EARNING', update_wallet=True)
        add('42', update_wallet=False)
        add('-20.50', update_wallet=True)
        add('7', None, imported=True)
        add('3', wallet=second, label=label, update_wallet=True)
        rent = add('900', recurrent=True)
        recurrency = apps.get_model('hubModels', 'TransactionRecurrency').objects.create(
            transaction=rent, amount=1, duration='MONTHS')
        old.objects.filter(pk=rent.pk).update(recurrency_id=recurrency.pk)

        self.migrate(latest)
        from core import ledger
        from hubModels.models import RecurringTransaction, Wallet
        upgraded = Wallet.objects.get()
        self.assertEqual(ledger.net_worth(upgraded)['total_balance'], Decimal('1239.56'))
        self.assertEqual(ledger.totals(upgraded.transactions.all()),
                         ledger.Totals(Decimal('500.00'), Decimal('124.60')))
        self.assertEqual(upgraded.transactions.get(label__name='Food').value, 3)
        self.assertEqual(upgraded.transactions.count(), 6)
        schedule = RecurringTransaction.objects.get()
        self.assertEqual((schedule.value, schedule.frequency, schedule.is_active), (900, 'MONTHLY', False))

        apps = self.migrate([BEFORE])
        restored = apps.get_model('hubModels', 'Transaction').objects
        self.assertEqual(apps.get_model('hubModels', 'Wallet').objects.get().current_amount, Decimal('1239.56'))
        self.assertEqual(restored.aggregate(total=Sum('value'))['total'], Decimal('1531.60'))
        self.assertEqual(restored.filter(recurrent=True).count(), 1)
        self.assertTrue(restored.filter(value=Decimal('-20.50')).exists())
