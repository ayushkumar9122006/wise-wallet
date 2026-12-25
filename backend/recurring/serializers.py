from decimal import Decimal

from rest_framework import serializers

from core.api import ModelSerializer, OwnedPrimaryKeyRelatedField
from core.periods import user_today
from hubModels.models import Account, CustomLabel, RecurringTransaction
from transactions.serializers import EntryRulesMixin

from . import services


class RecurringSerializer(EntryRulesMixin, ModelSerializer):
    amount = serializers.DecimalField(source='value', max_digits=15, decimal_places=2, min_value=Decimal('0.01'))
    account = OwnedPrimaryKeyRelatedField(queryset=Account.objects.all(), required=False)
    transfer_account = OwnedPrimaryKeyRelatedField(queryset=Account.objects.all(), allow_null=True, required=False)
    category = OwnedPrimaryKeyRelatedField(source='label', queryset=CustomLabel.objects.all(), allow_null=True,
                                           required=False)
    account_name = serializers.CharField(source='account.name', read_only=True)
    category_name = serializers.CharField(source='label.name', read_only=True, default=None)
    category_color = serializers.CharField(source='label.color', read_only=True, default=None)
    monthly_amount = serializers.SerializerMethodField(help_text='Average per month')
    interval = serializers.IntegerField(min_value=1, max_value=365, default=1)
    remind_days_before = serializers.IntegerField(min_value=0, max_value=30, default=2, help_text='0 for none')

    class Meta:
        model = RecurringTransaction
        fields = (
            'id', 'title', 'type', 'amount', 'account', 'account_name', 'transfer_account', 'category',
            'category_name', 'category_color', 'payment_method', 'notes', 'frequency', 'interval', 'start_date',
            'end_date', 'next_date', 'is_active', 'remind_days_before', 'monthly_amount',
        )
        read_only_fields = ('next_date', 'is_active')

    def get_monthly_amount(self, schedule) -> str:
        return str(services.monthly_cost(schedule))

    def validate(self, attrs):
        if self.instance is None and 'account' not in attrs:
            attrs['account'] = self.context['request'].user.get_wallet().default_account
        start, end = self.current(attrs, 'start_date'), self.current(attrs, 'end_date')
        if end and end < start:
            raise serializers.ValidationError({'end_date': 'The end date is before the start date.'})
        return self.check_entry(attrs)

    def save(self, **kwargs):
        """
        Schedules always continue from today. Entering one that began last year
        does not flood the ledger with a year of transactions.
        """
        schedule = super().save(**kwargs)
        services.reschedule(schedule, user_today(self.context['request'].user))
        return schedule
