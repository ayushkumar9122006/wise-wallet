import random
from datetime import timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from budgets.models import Budget
from core.periods import month_of, months_back, user_today
from hubModels.models import Account, HubUser, RecurringTransaction, SavingPlan, Transaction
from notifications.services import process_user

EMAIL = 'demo@example.com'
SHOPS = {  # category: (titles, purchases a month, typical amount)
    'Groceries': (['Green Valley Market', 'Corner Grocer', 'Farmers Market'], 9, 46),
    'Eating out': (['Noodle House', 'Cafe Luna', 'Pizza Forno', 'Taco Bar'], 7, 24),
    'Transport': (['City Metro', 'Fuel Stop', 'Taxi'], 6, 19),
    'Shopping': (['Book Nook', 'Homeware Co', 'Shoe Store'], 2, 65),
    'Entertainment': (['Cinema', 'Concert tickets'], 2, 28),
    'Health': (['Pharmacy', 'Dentist'], 1, 38),
}


class Command(BaseCommand):
    help = f'Development only: creates {EMAIL} with invented data, replacing it if it exists.'

    def add_arguments(self, parser):
        parser.add_argument('--password', required=True)
        parser.add_argument('--months', type=int, default=20)
        parser.add_argument('--scale', type=int, default=1, help='Multiplies the number of purchases, for load tests')

    @transaction.atomic
    def handle(self, *args, password, months, scale, **options):
        if not settings.DEBUG:
            raise CommandError('This only runs with DEBUG=True.')
        rng = random.Random(7)
        old = HubUser.objects.filter(email=EMAIL).first()
        if old:
            old.get_wallet().transactions.all().delete()
            old.get_wallet().recurring.all().delete()
            old.delete()
        user = HubUser.objects.create_user(email=EMAIL, password=password, first_name='Demo', last_name='User')
        wallet, today = user.get_wallet(), user_today(user)
        labels = {c.name: c for c in wallet.labels.all()}
        main = wallet.default_account
        savings = Account.objects.create(wallet=wallet, name='Savings', kind='SAVINGS', opening_balance=2500)
        card = Account.objects.create(wallet=wallet, name='Credit card', kind='CREDIT_CARD', opening_balance=-320)
        Account.objects.create(wallet=wallet, name='Car loan', kind='LOAN', opening_balance=-4200)

        rows = []

        def add(day, title, value, category=None, type_='EXPENSE', account=main, **fields):
            if day <= today:
                rows.append(Transaction(wallet=wallet, account=account, title=title, date=day, type=type_,
                                        value=Decimal(str(round(value, 2))), update_wallet=True,
                                        label=labels.get(category), **fields))

        periods = [*months_back(today, months), month_of(today)]
        for index, month in enumerate(periods):
            first = month.start
            add(first, 'Salary', 3400 + 8 * index, 'Salary', 'EARNING', payment_method='BANK_TRANSFER')
            add(first + timedelta(days=2), 'Rent', 1150, 'Housing', payment_method='BANK_TRANSFER')
            add(first + timedelta(days=5), 'Electricity', rng.uniform(55, 90) * (1.4 if first.month in (12, 1, 2) else 1),
                'Utilities')
            add(first + timedelta(days=8), 'Music streaming', 10.99, 'Subscriptions', account=card)
            add(first + timedelta(days=3), 'To savings', 300, type_='TRANSFER', transfer_account=savings)
            for category, (titles, count, typical) in SHOPS.items():
                for _ in range(count * scale + rng.choice((-1, 0, 1))):
                    add(first + timedelta(days=rng.randrange(month.days)), rng.choice(titles),
                        max(typical * rng.lognormvariate(0, 0.35) * (1.25 if first.month == 12 else 1), 2), category,
                        account=rng.choice((main, card)), payment_method=rng.choice(('DEBIT_CARD', 'CREDIT_CARD', 'CASH')))
        add(today - timedelta(days=3), 'New sofa', 740, 'Shopping', account=card)
        add(today - timedelta(days=6), 'Homeware Co', 42, 'Shopping', account=card, is_refund=True)
        Transaction.objects.bulk_create(rows, batch_size=1000)

        next_month = month_of(today).end + timedelta(days=1)
        for title, value, category, when, frequency in (
            ('Rent', 1150, 'Housing', next_month + timedelta(days=2), 'MONTHLY'),
            ('Music streaming', '10.99', 'Subscriptions', next_month + timedelta(days=8), 'MONTHLY'),
            ('Gym', 35, 'Health', today + timedelta(days=2), 'MONTHLY'),
            ('Car insurance', 420, 'Transport', today + timedelta(days=20), 'YEARLY'),
        ):
            RecurringTransaction.objects.create(wallet=wallet, account=main, title=title, type='EXPENSE', value=value,
                                                label=labels[category], frequency=frequency, start_date=when, next_date=when)
        start = periods[-3].start if len(periods) > 2 else periods[0].start
        for name, category, amount, rollover in (('Groceries', 'Groceries', 600, False), ('Eating out', 'Eating out', 190, True),
                                                 ('Shopping', 'Shopping', 200, False), ('Everything', None, 3800, False)):
            Budget.objects.create(wallet=wallet, name=name, category=labels.get(category), amount=amount, start_date=start,
                                  rollover=rollover)
        for title, target, kind, saved, monthly in (('Emergency fund', 7500, 'EMERGENCY', 300, 300),
                                                    ('Summer in Lisbon', 1800, 'VACATION', 210, 200)):
            goal = SavingPlan.objects.create(wallet=wallet, title=title, amount=target, kind=kind, monthly_contribution=monthly,
                                             goal_date=today + relativedelta(months=10))
            for n in range(5, 0, -1):
                goal.contributions.create(amount=saved, date=today - relativedelta(months=n))
        process_user(user)
        self.stdout.write(f'Created {EMAIL} with {len(rows)} transactions.')
