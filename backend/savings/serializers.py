from decimal import Decimal

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.api import CalendarDateField, ModelSerializer
from core.periods import user_today
from hubModels.models import SavingPlan

from . import services
from .models import SavingsContribution


class GoalSerializer(ModelSerializer):
    name = serializers.CharField(source='title', max_length=50)
    target_amount = serializers.DecimalField(source='amount', max_digits=15, decimal_places=2,
                                             min_value=Decimal('0.01'))
    target_date = CalendarDateField(source='goal_date', allow_null=True, required=False)
    monthly_contribution = serializers.DecimalField(max_digits=15, decimal_places=2, min_value=Decimal('0.01'),
                                                    allow_null=True, required=False,
                                                    help_text='A plan. Only contributions count as saved.')
    status = serializers.SerializerMethodField()

    class Meta:
        model = SavingPlan
        fields = ('id', 'name', 'description', 'kind', 'priority', 'target_amount', 'target_date',
                  'monthly_contribution', 'active', 'status')

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_status(self, plan):
        statuses = self.context.get('statuses')
        if statuses is None:
            today = user_today(self.context['request'].user)
            return services.statuses(SavingPlan.objects.filter(pk=plan.pk), today)[0].as_dict()
        return statuses[plan.pk].as_dict()


class ContributionSerializer(ModelSerializer):
    class Meta:
        model = SavingsContribution
        fields = ('id', 'amount', 'date', 'note')

    def validate_amount(self, value):
        if value == 0:
            raise serializers.ValidationError('Enter an amount other than zero.')
        return value

    def validate_date(self, value):
        if value > user_today(self.context['request'].user):
            raise serializers.ValidationError('Record a contribution once it has been made.')
        return value
