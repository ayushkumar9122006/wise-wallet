"""
Moves existing data to the new structure without changing any balance or total.

* Each wallet's stored balance becomes a "Main account" that works out to the same figure.
* Negative amounts become positive refunds, which have the same effect on totals.
* Recurring templates, which were stored but never executed, become *paused* schedules.
"""
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from django.db import migrations
from django.utils import timezone

FREQUENCIES = {'DAYS': 'DAILY', 'WEEKS': 'WEEKLY', 'MONTHS': 'MONTHLY', 'YEARS': 'YEARLY'}
STEPS = {'DAILY': 'days', 'WEEKLY': 'weeks', 'MONTHLY': 'months', 'YEARLY': 'years'}


def merge_duplicate_wallets(apps):
    """One wallet per user was intended but never enforced."""
    Wallet = apps.get_model('hubModels', 'Wallet')
    kept = {}
    for wallet in Wallet.objects.order_by('id'):
        first = kept.setdefault(wallet.user_id, wallet)
        if first is wallet:
            continue
        for model in ('Transaction', 'CustomLabel', 'SavingPlan'):
            apps.get_model('hubModels', model).objects.filter(wallet=wallet).update(wallet=first)
        first.current_amount += wallet.current_amount
        first.save()
        wallet.delete()


def forwards(apps, schema_editor):
    Account = apps.get_model('hubModels', 'Account')
    HubUser = apps.get_model('hubModels', 'HubUser')
    Recurring = apps.get_model('hubModels', 'RecurringTransaction')
    Recurrency = apps.get_model('hubModels', 'TransactionRecurrency')
    Transaction = apps.get_model('hubModels', 'Transaction')
    Wallet = apps.get_model('hubModels', 'Wallet')

    HubUser.objects.update(currency='BRL')
    merge_duplicate_wallets(apps)
    today = timezone.now().date()

    for wallet in Wallet.objects.all().iterator():
        account = Account.objects.create(wallet=wallet, name='Main account', kind='BANK', is_default=True)

        for old in Transaction.objects.filter(wallet=wallet, recurrent=True):
            recurrency = Recurrency.objects.filter(transaction=old).first()
            if recurrency and old.value:
                frequency = FREQUENCIES[recurrency.duration]
                interval = min(max(recurrency.amount, 1), 1000)
                next_date, count = old.date, 0
                while next_date < today:
                    count += 1
                    next_date = old.date + relativedelta(**{STEPS[frequency]: interval * count})
                end = recurrency.end_date.date() if recurrency.end_date else None
                Recurring.objects.create(
                    wallet=wallet, account=account, title=old.title, type=old.type or 'EXPENSE',
                    value=abs(old.value), label=old.label, frequency=frequency, interval=interval,
                    start_date=old.date, end_date=end if end and end >= old.date else None,
                    next_date=next_date, is_active=False,
                )
            Transaction.objects.filter(base_transaction=old).update(base_transaction=None)
            Transaction.objects.filter(pk=old.pk).update(recurrency=None)
            Recurrency.objects.filter(transaction=old).delete()
            old.delete()

        effect = Decimal(0)
        for row in Transaction.objects.filter(wallet=wallet).iterator():
            if row.update_wallet and row.type:
                effect += row.value if row.type == 'EARNING' else -row.value
            fields = {'account': account}
            if row.value < 0:
                fields.update(value=-row.value, is_refund=True)
            Transaction.objects.filter(pk=row.pk).update(**fields)
        account.opening_balance = wallet.current_amount - effect
        account.save()


def backwards(apps, schema_editor):
    """Restores the old shape. Transfers have no equivalent there and are left without a type."""
    Account = apps.get_model('hubModels', 'Account')
    Recurring = apps.get_model('hubModels', 'RecurringTransaction')
    Recurrency = apps.get_model('hubModels', 'TransactionRecurrency')
    Transaction = apps.get_model('hubModels', 'Transaction')
    Wallet = apps.get_model('hubModels', 'Wallet')
    durations = {new: old for old, new in FREQUENCIES.items()}

    for wallet in Wallet.objects.all().iterator():
        liquid = {a.pk: a for a in Account.objects.filter(wallet=wallet, kind__in=['CASH', 'BANK', 'SAVINGS'])}
        balance = sum((a.opening_balance for a in liquid.values()), Decimal(0))
        for row in Transaction.objects.filter(wallet=wallet).iterator():
            value = -row.value if row.is_refund else row.value
            if row.update_wallet and row.type:
                if row.account_id in liquid:
                    balance += value if row.type == 'EARNING' else -value
                if row.transfer_account_id in liquid:
                    balance += value
            Transaction.objects.filter(pk=row.pk).update(
                value=value, is_refund=False, transfer_account=None, account=None, recurring=None,
                type=None if row.type == 'TRANSFER' else row.type,
                update_wallet=row.update_wallet and row.type != 'TRANSFER')
        for schedule in Recurring.objects.filter(wallet=wallet).exclude(type='TRANSFER'):
            quarterly = schedule.frequency == 'QUARTERLY'
            template = Transaction.objects.create(
                wallet_id=wallet.pk, title=schedule.title, type=schedule.type, value=schedule.value,
                date=schedule.start_date, label_id=schedule.label_id, recurrent=True)
            recurrency = Recurrency.objects.create(
                transaction_id=template.pk, amount=schedule.interval * (3 if quarterly else 1),
                duration='MONTHS' if quarterly else durations[schedule.frequency])
            Transaction.objects.filter(pk=template.pk).update(recurrency_id=recurrency.pk)
        wallet.current_amount = balance
        wallet.save()
    Recurring.objects.all().delete()
    Account.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [('hubModels', '0013_accounts_schedules_and_details')]
    operations = [migrations.RunPython(forwards, backwards)]
