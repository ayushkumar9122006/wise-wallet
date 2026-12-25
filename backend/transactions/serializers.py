from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.api import ModelSerializer, OwnedPrimaryKeyRelatedField
from hubModels.models import Account, CustomLabel, Transaction


class CategorySerializer(serializers.ModelSerializer):
    parent = OwnedPrimaryKeyRelatedField(queryset=CustomLabel.objects.all(), allow_null=True, required=False)
    parent_name = serializers.CharField(source='parent.name', read_only=True, default=None)

    class Meta:
        model = CustomLabel
        fields = ('id', 'name', 'color', 'kind', 'parent', 'parent_name', 'archived')

    def validate_parent(self, parent):
        if parent is None:
            return None
        if parent.parent_id:
            raise serializers.ValidationError('Categories can only be nested one level deep.')
        if self.instance and (parent.pk == self.instance.pk or self.instance.children.exists()):
            raise serializers.ValidationError('A category with subcategories cannot be moved under another.')
        return parent

    def validate(self, attrs):
        name = attrs.get('name', getattr(self.instance, 'name', None))
        parent = attrs.get('parent', getattr(self.instance, 'parent', None))
        wallet = self.context['request'].user.get_wallet()
        same = wallet.labels.filter(name__iexact=name, parent=parent)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError({'name': 'You already have a category with this name.'})
        return attrs


class EntryRulesMixin:
    """Rules shared by transactions and the schedules that create them."""

    def current(self, attrs, name):
        return attrs[name] if name in attrs else getattr(self.instance, name, None)

    def check_entry(self, attrs):
        type_ = self.current(attrs, 'type')
        account, target = self.current(attrs, 'account'), self.current(attrs, 'transfer_account')
        category = self.current(attrs, 'label')
        if not type_:
            raise serializers.ValidationError({'type': 'Choose income, expense or transfer.'})
        if type_ == Transaction.TRANSFER:
            if target is None:
                raise serializers.ValidationError({'transfer_account': 'Choose the account the money went to.'})
            if target == account:
                raise serializers.ValidationError({'transfer_account': 'Choose two different accounts.'})
            if self.current(attrs, 'is_refund'):
                raise serializers.ValidationError({'is_refund': 'A transfer cannot be a refund.'})
            attrs['label'] = None
        else:
            attrs['transfer_account'] = None
            if category and category.kind not in (CustomLabel.ANY, type_):
                raise serializers.ValidationError(
                    {'category': f'"{category.name}" is not a category for this type of transaction.'})
        return attrs


class TransactionSerializer(EntryRulesMixin, ModelSerializer):
    amount = serializers.DecimalField(source='value', max_digits=15, decimal_places=2, min_value=Decimal('0.01'))
    account = OwnedPrimaryKeyRelatedField(queryset=Account.objects.all(), required=False)
    transfer_account = OwnedPrimaryKeyRelatedField(queryset=Account.objects.all(), allow_null=True, required=False)
    category = OwnedPrimaryKeyRelatedField(source='label', queryset=CustomLabel.objects.all(), allow_null=True,
                                           required=False)
    account_name = serializers.CharField(source='account.name', read_only=True)
    transfer_account_name = serializers.CharField(source='transfer_account.name', read_only=True, default=None)
    category_detail = serializers.SerializerMethodField()
    affects_balance = serializers.BooleanField(source='update_wallet', default=True)
    needs_review = serializers.BooleanField(source='imported', read_only=True)
    receipt_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Transaction
        fields = (
            'id', 'title', 'type', 'amount', 'date', 'is_refund', 'account', 'account_name', 'transfer_account',
            'transfer_account_name', 'category', 'category_detail', 'payment_method', 'notes', 'affects_balance',
            'needs_review', 'recurring', 'receipt_count',
        )
        read_only_fields = ('recurring',)
        extra_kwargs = {'type': {'required': True, 'allow_null': False, 'allow_blank': False}}

    @extend_schema_field(CategorySerializer)
    def get_category_detail(self, obj):
        label = obj.label
        if label is None:
            return None
        return {'id': label.pk, 'name': label.name, 'color': label.color,
                'parent_name': label.parent.name if label.parent else None}

    def validate(self, attrs):
        if self.instance is None and 'account' not in attrs:
            attrs['account'] = self.context['request'].user.get_wallet().default_account
        return self.check_entry(attrs)

    def update(self, instance, validated_data):
        # Saving an imported transaction is what "reviewed" means
        validated_data['imported'] = False
        return super().update(instance, validated_data)
