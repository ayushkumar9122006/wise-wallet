from decimal import Decimal

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.api import ModelSerializer, OwnedPrimaryKeyRelatedField
from core.periods import user_today
from hubModels.models import CustomLabel

from . import services
from .models import Budget


class BudgetSerializer(ModelSerializer):
    category = OwnedPrimaryKeyRelatedField(queryset=CustomLabel.objects.all(), allow_null=True, required=False,
                                           help_text='Empty for all spending')
    category_name = serializers.CharField(source='category.name', read_only=True, default=None)
    category_color = serializers.CharField(source='category.color', read_only=True, default=None)
    amount = serializers.DecimalField(max_digits=15, decimal_places=2, min_value=Decimal('0.01'))
    status = serializers.SerializerMethodField()

    class Meta:
        model = Budget
        fields = ('id', 'name', 'category', 'category_name', 'category_color', 'amount', 'period', 'start_date',
                  'end_date', 'rollover', 'is_active', 'status')

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_status(self, budget):
        statuses = self.context.get('statuses')
        if statuses is None:
            today = user_today(self.context['request'].user)
            return services.statuses(budget.wallet, today, [budget])[0].as_dict()
        return statuses[budget.pk].as_dict()

    def validate(self, attrs):
        def current(name):
            return attrs[name] if name in attrs else getattr(self.instance, name, None)

        start, end, period = current('start_date'), current('end_date'), current('period')
        if period == Budget.Period.CUSTOM and not end:
            raise serializers.ValidationError({'end_date': 'A custom period needs an end date.'})
        if end and end < start:
            raise serializers.ValidationError({'end_date': 'The end date is before the start date.'})
        if period == Budget.Period.CUSTOM and current('rollover'):
            raise serializers.ValidationError({'rollover': 'Only weekly and monthly budgets can roll over.'})
        category = current('category')
        if category and category.kind == 'EARNING':
            raise serializers.ValidationError({'category': 'Budgets limit spending. Choose an expense category.'})
        return attrs
