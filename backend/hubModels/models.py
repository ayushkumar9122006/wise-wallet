"""
The ledger: who the user is, where their money is, and what moved.

Balances are never stored. They are derived from ``Account.opening_balance`` plus
transactions (see ``core.ledger``), so they cannot drift out of step.
"""
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q

from .managers import HubUserManager, TransactionsQueryset


class HubUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField('email address', unique=True)
    first_name = models.CharField('first name', max_length=30, blank=True)
    last_name = models.CharField('last name', max_length=30, blank=True)
    date_joined = models.DateTimeField('date joined', auto_now_add=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    currency = models.CharField(max_length=3, default='USD', help_text='ISO 4217 code')
    timezone = models.CharField(max_length=64, default='UTC', help_text='IANA name')
    email_notifications = models.BooleanField(default=False)

    objects = HubUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        verbose_name = 'user'
        verbose_name_plural = 'users'

    def get_wallet(self) -> 'Wallet':
        """The user's wallet, created on first use for users added in the admin."""
        try:
            return self.wallet
        except Wallet.DoesNotExist:
            return Wallet.provision(self)

    def get_full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    def get_short_name(self):
        return self.first_name


class Wallet(models.Model):
    """Everything one user owns. The unit of data isolation."""
    user = models.OneToOneField(HubUser, on_delete=models.CASCADE, related_name='wallet')

    DEFAULT_CATEGORIES = [
        ('Salary', 'EARNING', '#008a17'), ('Other income', 'EARNING', '#00b894'),
        ('Housing', 'EXPENSE', '#257de0'), ('Groceries', 'EXPENSE', '#f47230'),
        ('Eating out', 'EXPENSE', '#ec4647'), ('Transport', 'EXPENSE', '#f2a600'),
        ('Utilities', 'EXPENSE', '#6a4ce2'), ('Health', 'EXPENSE', '#ee7fac'),
        ('Entertainment', 'EXPENSE', '#00b894'), ('Shopping', 'EXPENSE', '#9887ef'),
        ('Education', 'EXPENSE', '#1757ac'), ('Subscriptions', 'EXPENSE', '#e24d8b'),
    ]

    def __str__(self):
        return f'Wallet {self.pk}'

    @classmethod
    def provision(cls, user) -> 'Wallet':
        wallet = cls.objects.create(user=user)
        Account.objects.create(wallet=wallet, name='Main account', kind=Account.Kind.BANK, is_default=True)
        CustomLabel.objects.bulk_create(
            CustomLabel(wallet=wallet, name=name, kind=kind, color=color)
            for name, kind, color in cls.DEFAULT_CATEGORIES
        )
        return wallet

    @property
    def default_account(self) -> 'Account':
        return self.accounts.order_by('-is_default', 'archived', 'id').first()


class WalletBasedModel(models.Model):
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class Account(WalletBasedModel):
    class Kind(models.TextChoices):
        CASH = 'CASH', 'Cash'
        BANK = 'BANK', 'Bank account'
        SAVINGS = 'SAVINGS', 'Savings account'
        INVESTMENT = 'INVESTMENT', 'Investment'
        PROPERTY = 'PROPERTY', 'Property or other asset'
        CREDIT_CARD = 'CREDIT_CARD', 'Credit card'
        LOAN = 'LOAN', 'Loan or other debt'

    #: Money that can be spent now; summed as "total balance"
    LIQUID = (Kind.CASH, Kind.BANK, Kind.SAVINGS)
    #: Balances here are negative while money is owed
    LIABILITIES = (Kind.CREDIT_CARD, Kind.LOAN)

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='accounts')
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.BANK)
    opening_balance = models.DecimalField(decimal_places=2, max_digits=15, default=0)
    is_default = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_default', 'name']
        constraints = [
            models.UniqueConstraint(fields=['wallet'], condition=Q(is_default=True), name='one_default_account'),
        ]

    def __str__(self):
        return self.name

    @property
    def is_liability(self) -> bool:
        return self.kind in self.LIABILITIES


class CustomLabel(WalletBasedModel):
    """A category. Named "label" in the original schema and API."""
    ANY = 'ANY'
    KINDS = [('EXPENSE', 'Expense'), ('EARNING', 'Income'), (ANY, 'Any')]

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='labels')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    name = models.CharField(max_length=30)
    color = models.CharField(max_length=7, validators=[RegexValidator(r'^#[0-9a-fA-F]{6}$', 'Use a #rrggbb colour.')])
    kind = models.CharField(max_length=7, choices=KINDS, default=ANY)
    archived = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'category'
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class PaymentMethod(models.TextChoices):
    CASH = 'CASH', 'Cash'
    DEBIT_CARD = 'DEBIT_CARD', 'Debit card'
    CREDIT_CARD = 'CREDIT_CARD', 'Credit card'
    BANK_TRANSFER = 'BANK_TRANSFER', 'Bank transfer'
    MOBILE = 'MOBILE', 'Mobile payment'
    CHEQUE = 'CHEQUE', 'Cheque'
    OTHER = 'OTHER', 'Other'


EXPENSE, EARNING, TRANSFER = 'EXPENSE', 'EARNING', 'TRANSFER'
TRANSACTION_TYPES = [(EXPENSE, 'Expense'), (EARNING, 'Income'), (TRANSFER, 'Transfer')]


def _transfer_constraint(name):
    """A transfer has a different target account; nothing else has a target."""
    return models.CheckConstraint(name=name, condition=(
        (Q(type=TRANSFER) & Q(transfer_account__isnull=False) & ~Q(transfer_account=F('account')))
        | ((~Q(type=TRANSFER) | Q(type__isnull=True)) & Q(transfer_account__isnull=True))
    ))


class RecurringTransaction(WalletBasedModel):
    """A schedule that creates transactions. Executed by ``recurring.services``."""
    class Frequency(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        YEARLY = 'YEARLY', 'Yearly'

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='recurring')
    title = models.CharField(max_length=200)
    type = models.CharField(max_length=8, choices=TRANSACTION_TYPES)
    value = models.DecimalField(decimal_places=2, max_digits=15)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='+')
    transfer_account = models.ForeignKey(Account, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    label = models.ForeignKey(CustomLabel, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    payment_method = models.CharField(max_length=13, choices=PaymentMethod.choices, blank=True)
    notes = models.TextField(blank=True, max_length=2000)

    frequency = models.CharField(max_length=9, choices=Frequency.choices)
    interval = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    next_date = models.DateField(null=True, blank=True, help_text='Empty once the schedule has ended')
    is_active = models.BooleanField(default=True, help_text='False while paused')
    remind_days_before = models.PositiveSmallIntegerField(default=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['next_date', 'id']
        indexes = [models.Index(fields=['is_active', 'next_date'], name='recurring_due_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(value__gt=0), name='recurring_value_positive'),
            models.CheckConstraint(condition=Q(interval__gte=1), name='recurring_interval_positive'),
            models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=F('start_date')),
                                   name='recurring_ends_after_start'),
            _transfer_constraint('recurring_transfer_target'),
        ]

    def __str__(self):
        return self.title


class Transaction(WalletBasedModel):
    EXPENSE, EARNING, TRANSFER = EXPENSE, EARNING, TRANSFER
    TRANSACTION_TYPES = TRANSACTION_TYPES

    title = models.CharField(max_length=200)
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='transactions')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='transactions')
    transfer_account = models.ForeignKey(Account, on_delete=models.PROTECT, null=True, blank=True,
                                         related_name='incoming_transfers')
    value = models.DecimalField(decimal_places=2, max_digits=15, help_text='Never negative; see is_refund')
    date = models.DateField()
    # Null only for imported documents the user has not reviewed yet
    type = models.CharField(max_length=8, choices=TRANSACTION_TYPES, null=True, blank=True)
    is_refund = models.BooleanField(default=False, help_text='Money back: reverses the effect of the type')
    label = models.ForeignKey(CustomLabel, on_delete=models.SET_NULL, null=True, blank=True)
    payment_method = models.CharField(max_length=13, choices=PaymentMethod.choices, blank=True)
    notes = models.TextField(blank=True, max_length=2000)
    imported = models.BooleanField(default=False, null=True, blank=True, help_text='Imported and awaiting review')
    update_wallet = models.BooleanField(default=False, help_text='Whether it changes the account balance')
    recurring = models.ForeignKey(RecurringTransaction, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='occurrences')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TransactionsQueryset.as_manager()

    class Meta:
        ordering = ['-date', '-id']
        indexes = [
            models.Index(fields=['wallet', 'date'], name='tx_wallet_date_idx'),
            models.Index(fields=['wallet', 'type', 'date'], name='tx_wallet_type_date_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(value__gte=0), name='tx_value_not_negative'),
            _transfer_constraint('tx_transfer_target'),
            models.UniqueConstraint(fields=['recurring', 'date'], name='tx_one_per_occurrence'),
        ]

    def __str__(self):
        return self.title


class SavingPlan(WalletBasedModel):
    """A savings goal. Money saved is the sum of its contributions."""
    class Kind(models.TextChoices):
        EMERGENCY = 'EMERGENCY', 'Emergency fund'
        VACATION = 'VACATION', 'Vacation'
        EDUCATION = 'EDUCATION', 'Education'
        CUSTOM = 'CUSTOM', 'Custom'

    class Priority(models.IntegerChoices):
        HIGH = 1, 'High'
        MEDIUM = 2, 'Medium'
        LOW = 3, 'Low'

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='saving_plans')
    title = models.CharField(max_length=50)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(decimal_places=2, max_digits=15, help_text='Target')
    kind = models.CharField(max_length=9, choices=Kind.choices, default=Kind.CUSTOM)
    priority = models.PositiveSmallIntegerField(choices=Priority.choices, default=Priority.MEDIUM)
    monthly_contribution = models.DecimalField(decimal_places=2, max_digits=15, null=True, blank=True,
                                               help_text='A plan, never counted as saved')
    goal_date = models.DateField(blank=True, null=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'savings goal'
        ordering = ['-active', 'priority', 'goal_date', 'id']

    def __str__(self):
        return self.title
