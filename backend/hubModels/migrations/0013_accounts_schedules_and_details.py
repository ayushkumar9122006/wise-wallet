"""Adds columns and tables. Nothing is removed or constrained until data has moved (0014)."""
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

TYPES = [('EXPENSE', 'Expense'), ('EARNING', 'Income'), ('TRANSFER', 'Transfer')]
PAYMENT_METHODS = [
    ('CASH', 'Cash'), ('DEBIT_CARD', 'Debit card'), ('CREDIT_CARD', 'Credit card'),
    ('BANK_TRANSFER', 'Bank transfer'), ('MOBILE', 'Mobile payment'), ('CHEQUE', 'Cheque'), ('OTHER', 'Other'),
]
cascade, protect, set_null = (getattr(django.db.models.deletion, n) for n in ('CASCADE', 'PROTECT', 'SET_NULL'))


class Migration(migrations.Migration):
    dependencies = [('hubModels', '0012_alter_transaction_recurrency')]

    operations = [
        # Users. Existing ones saw BRL everywhere, so they keep it (see 0014).
        migrations.AddField('hubuser', 'currency', models.CharField(default='USD', help_text='ISO 4217 code', max_length=3)),
        migrations.AddField('hubuser', 'timezone', models.CharField(default='UTC', help_text='IANA name', max_length=64)),
        migrations.AddField('hubuser', 'email_notifications', models.BooleanField(default=False)),

        migrations.CreateModel(
            name='Account',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=60)),
                ('kind', models.CharField(max_length=12, default='BANK', choices=[
                    ('CASH', 'Cash'), ('BANK', 'Bank account'), ('SAVINGS', 'Savings account'),
                    ('INVESTMENT', 'Investment'), ('PROPERTY', 'Property or other asset'),
                    ('CREDIT_CARD', 'Credit card'), ('LOAN', 'Loan or other debt')])),
                ('opening_balance', models.DecimalField(decimal_places=2, default=0, max_digits=15)),
                ('is_default', models.BooleanField(default=False)),
                ('archived', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('wallet', models.ForeignKey(on_delete=cascade, related_name='accounts', to='hubModels.wallet')),
            ],
            options={'ordering': ['-is_default', 'name']},
        ),

        # Labels become categories
        migrations.AddField('customlabel', 'parent', models.ForeignKey(
            blank=True, null=True, on_delete=cascade, related_name='children', to='hubModels.customlabel')),
        migrations.AddField('customlabel', 'kind', models.CharField(
            choices=[('EXPENSE', 'Expense'), ('EARNING', 'Income'), ('ANY', 'Any')], default='ANY', max_length=7)),
        migrations.AddField('customlabel', 'archived', models.BooleanField(default=False)),
        migrations.AlterField('customlabel', 'color', models.CharField(max_length=7, validators=[
            django.core.validators.RegexValidator('^#[0-9a-fA-F]{6}$', 'Use a #rrggbb colour.')])),
        migrations.AlterModelOptions('customlabel', {
            'ordering': ['name'], 'verbose_name': 'category', 'verbose_name_plural': 'categories'}),

        migrations.CreateModel(
            name='RecurringTransaction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200)),
                ('type', models.CharField(choices=TYPES, max_length=8)),
                ('value', models.DecimalField(decimal_places=2, max_digits=15)),
                ('payment_method', models.CharField(blank=True, choices=PAYMENT_METHODS, max_length=13)),
                ('notes', models.TextField(blank=True, max_length=2000)),
                ('frequency', models.CharField(max_length=9, choices=[
                    ('DAILY', 'Daily'), ('WEEKLY', 'Weekly'), ('MONTHLY', 'Monthly'),
                    ('QUARTERLY', 'Quarterly'), ('YEARLY', 'Yearly')])),
                ('interval', models.PositiveSmallIntegerField(
                    default=1, validators=[django.core.validators.MinValueValidator(1)])),
                ('start_date', models.DateField()),
                ('end_date', models.DateField(blank=True, null=True)),
                ('next_date', models.DateField(blank=True, help_text='Empty once the schedule has ended', null=True)),
                ('is_active', models.BooleanField(default=True, help_text='False while paused')),
                ('remind_days_before', models.PositiveSmallIntegerField(default=2)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('account', models.ForeignKey(on_delete=protect, related_name='+', to='hubModels.account')),
                ('label', models.ForeignKey(blank=True, null=True, on_delete=set_null, related_name='+', to='hubModels.customlabel')),
                ('transfer_account', models.ForeignKey(blank=True, null=True, on_delete=protect, related_name='+', to='hubModels.account')),
                ('wallet', models.ForeignKey(on_delete=cascade, related_name='recurring', to='hubModels.wallet')),
            ],
            options={'ordering': ['next_date', 'id']},
        ),

        # Transactions
        migrations.AlterField('transaction', 'type', models.CharField(blank=True, choices=TYPES, max_length=8, null=True)),
        migrations.AlterField('transaction', 'value', models.DecimalField(
            decimal_places=2, help_text='Never negative; see is_refund', max_digits=15)),
        migrations.AlterField('transaction', 'imported', models.BooleanField(
            blank=True, default=False, help_text='Imported and awaiting review', null=True)),
        migrations.AlterField('transaction', 'update_wallet', models.BooleanField(
            default=False, help_text='Whether it changes the account balance')),
        # Nullable until 0014 has filled it
        migrations.AddField('transaction', 'account', models.ForeignKey(
            null=True, on_delete=protect, related_name='transactions', to='hubModels.account')),
        migrations.AddField('transaction', 'transfer_account', models.ForeignKey(
            blank=True, null=True, on_delete=protect, related_name='incoming_transfers', to='hubModels.account')),
        migrations.AddField('transaction', 'is_refund', models.BooleanField(
            default=False, help_text='Money back: reverses the effect of the type')),
        migrations.AddField('transaction', 'payment_method', models.CharField(
            blank=True, choices=PAYMENT_METHODS, default='', max_length=13), preserve_default=False),
        migrations.AddField('transaction', 'notes', models.TextField(
            blank=True, default='', max_length=2000), preserve_default=False),
        migrations.AddField('transaction', 'recurring', models.ForeignKey(
            blank=True, null=True, on_delete=set_null, related_name='occurrences', to='hubModels.recurringtransaction')),
        migrations.AddField('transaction', 'created_at', models.DateTimeField(
            auto_now_add=True, default=django.utils.timezone.now), preserve_default=False),
        migrations.AddField('transaction', 'updated_at', models.DateTimeField(auto_now=True)),
        migrations.AlterModelOptions('transaction', {'ordering': ['-date', '-id']}),

        # Saving plans become goals
        migrations.AlterField('savingplan', 'description', models.CharField(blank=True, max_length=200)),
        migrations.AlterField('savingplan', 'amount', models.DecimalField(decimal_places=2, help_text='Target', max_digits=15)),
        migrations.AddField('savingplan', 'kind', models.CharField(default='CUSTOM', max_length=9, choices=[
            ('EMERGENCY', 'Emergency fund'), ('VACATION', 'Vacation'), ('EDUCATION', 'Education'), ('CUSTOM', 'Custom')])),
        migrations.AddField('savingplan', 'priority', models.PositiveSmallIntegerField(
            choices=[(1, 'High'), (2, 'Medium'), (3, 'Low')], default=2)),
        migrations.AddField('savingplan', 'monthly_contribution', models.DecimalField(
            blank=True, decimal_places=2, help_text='A plan, never counted as saved', max_digits=15, null=True)),
        migrations.AddField('savingplan', 'created_at', models.DateTimeField(
            auto_now_add=True, default=django.utils.timezone.now), preserve_default=False),
        migrations.AlterModelOptions('savingplan', {
            'ordering': ['-active', 'priority', 'goal_date', 'id'], 'verbose_name': 'savings goal'}),
    ]
