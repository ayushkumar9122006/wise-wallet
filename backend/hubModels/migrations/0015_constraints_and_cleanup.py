"""Enforces the new rules and drops the columns that 0014 emptied."""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import F, Q


def transfer_target():
    return ((Q(type='TRANSFER') & Q(transfer_account__isnull=False) & ~Q(transfer_account=F('account')))
            | ((~Q(type='TRANSFER') | Q(type__isnull=True)) & Q(transfer_account__isnull=True)))


class Migration(migrations.Migration):
    dependencies = [('hubModels', '0014_move_balances_and_schedules')]

    operations = [
        migrations.RemoveField('transaction', 'recurrency'),
        migrations.RemoveField('transaction', 'base_transaction'),
        migrations.RemoveField('transaction', 'recurrent'),
        migrations.DeleteModel('TransactionRecurrency'),
        # The default is used only when reversing, before 0014 restores the figure
        migrations.AlterField('wallet', 'current_amount', models.DecimalField(decimal_places=2, default=0, max_digits=15)),
        migrations.RemoveField('wallet', 'current_amount'),
        migrations.AlterField('wallet', 'user', models.OneToOneField(
            on_delete=django.db.models.deletion.CASCADE, related_name='wallet', to=settings.AUTH_USER_MODEL)),
        migrations.AlterField('transaction', 'account', models.ForeignKey(
            on_delete=django.db.models.deletion.PROTECT, related_name='transactions', to='hubModels.account')),

        migrations.AddIndex('transaction', models.Index(fields=['wallet', 'date'], name='tx_wallet_date_idx')),
        migrations.AddIndex('transaction', models.Index(fields=['wallet', 'type', 'date'], name='tx_wallet_type_date_idx')),
        migrations.AddIndex('recurringtransaction', models.Index(fields=['is_active', 'next_date'], name='recurring_due_idx')),

        migrations.AddConstraint('account', models.UniqueConstraint(
            condition=Q(is_default=True), fields=('wallet',), name='one_default_account')),
        migrations.AddConstraint('transaction', models.CheckConstraint(condition=Q(value__gte=0), name='tx_value_not_negative')),
        migrations.AddConstraint('transaction', models.CheckConstraint(condition=transfer_target(), name='tx_transfer_target')),
        migrations.AddConstraint('transaction', models.UniqueConstraint(
            fields=('recurring', 'date'), name='tx_one_per_occurrence')),
        migrations.AddConstraint('recurringtransaction', models.CheckConstraint(
            condition=Q(value__gt=0), name='recurring_value_positive')),
        migrations.AddConstraint('recurringtransaction', models.CheckConstraint(
            condition=Q(interval__gte=1), name='recurring_interval_positive')),
        migrations.AddConstraint('recurringtransaction', models.CheckConstraint(
            condition=Q(end_date__isnull=True) | Q(end_date__gte=F('start_date')), name='recurring_ends_after_start')),
        migrations.AddConstraint('recurringtransaction', models.CheckConstraint(
            condition=transfer_target(), name='recurring_transfer_target')),
    ]
