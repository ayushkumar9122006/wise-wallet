from zoneinfo import available_timezones

from django.contrib.auth import password_validation
from django.db import transaction
from rest_framework import serializers

from core import ledger
from hubModels.models import Account, HubUser

TIMEZONES = available_timezones()


class PreferenceValidationMixin:
    def validate_currency(self, value):
        if len(value) != 3 or not value.isascii() or not value.isalpha():
            raise serializers.ValidationError('Use a three-letter currency code, such as USD.')
        return value.upper()

    def validate_timezone(self, value):
        if value not in TIMEZONES:
            raise serializers.ValidationError('Unknown timezone.')
        return value


class UserSerializer(PreferenceValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = HubUser
        fields = ('id', 'email', 'first_name', 'last_name', 'currency', 'timezone', 'email_notifications', 'date_joined')
        read_only_fields = ('email', 'date_joined')


class RegisterSerializer(PreferenceValidationMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta:
        model = HubUser
        fields = ('email', 'password', 'first_name', 'last_name', 'currency', 'timezone')
        extra_kwargs = {
            'first_name': {'required': True, 'allow_blank': False},
            # Checked case-insensitively below
            'email': {'validators': []},
        }

    def validate_email(self, value):
        value = value.lower()
        if HubUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate(self, attrs):
        person = HubUser(**{k: v for k, v in attrs.items() if k != 'password'})
        validate_password(attrs['password'], person)
        return attrs

    def create(self, validated_data):
        validated_data.setdefault('last_name', '')
        return HubUser.objects.create_user(**validated_data)


def validate_password(password, user, field='password'):
    from django.core.exceptions import ValidationError
    try:
        password_validation.validate_password(password, user)
    except ValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from None


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False, max_length=128)

    def validate_current_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('That is not your current password.')
        return value

    def validate(self, attrs):
        validate_password(attrs['new_password'], self.context['request'].user, 'new_password')
        return attrs


class AccountSerializer(serializers.ModelSerializer):
    """A place money sits. ``balance`` is negative while money is owed."""
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Account
        fields = ('id', 'name', 'kind', 'is_liability', 'balance', 'opening_balance', 'is_default', 'archived')
        extra_kwargs = {'opening_balance': {'write_only': True}}

    def get_balance(self, account) -> str:
        balances = self.context.get('balances')
        if balances is None:
            balances = ledger.account_balances(account.wallet)
        return str(balances[account.pk])

    def validate(self, attrs):
        if self.instance:
            if 'opening_balance' in attrs:
                raise serializers.ValidationError({'opening_balance': 'Use set-balance to correct a balance.'})
            if self.instance.is_default and attrs.get('is_default') is False:
                raise serializers.ValidationError({'is_default': 'Make another account the default instead.'})
        archived = attrs.get('archived', getattr(self.instance, 'archived', False))
        default = attrs.get('is_default', getattr(self.instance, 'is_default', False))
        if archived and default:
            raise serializers.ValidationError({'archived': 'The default account cannot be archived.'})
        return attrs

    @transaction.atomic
    def save(self, **kwargs):
        if self.validated_data.get('is_default'):
            wallet = kwargs.get('wallet') or self.instance.wallet
            wallet.accounts.filter(is_default=True).update(is_default=False)
        return super().save(**kwargs)


class BalanceSerializer(serializers.Serializer):
    balance = serializers.DecimalField(max_digits=15, decimal_places=2)
