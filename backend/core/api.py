"""Shared building blocks for the REST API."""
import logging
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import DateField, ProtectedError
from rest_framework import exceptions, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.utils.encoders import JSONEncoder
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class ExactJSONEncoder(JSONEncoder):
    """The framework turns decimals outside serializers into floats, which cannot hold every amount."""
    def default(self, obj):
        return str(obj) if isinstance(obj, Decimal) else super().default(obj)


class ExactJSONRenderer(JSONRenderer):
    encoder_class = ExactJSONEncoder


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 200


class Conflict(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This conflicts with existing data.'
    default_code = 'conflict'


def exception_handler(exc, context):
    """Validation errors become ``{"detail": first message, "errors": {field: [...]}}``."""
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(exc.messages)
    if isinstance(exc, ProtectedError):
        exc = Conflict('This is still used by other records, so it cannot be deleted.')
    response = drf_exception_handler(exc, context)
    if response is not None and isinstance(exc, exceptions.ValidationError):
        errors = response.data if isinstance(response.data, dict) else {'non_field_errors': response.data}
        response.data = {'detail': _first_message(errors), 'errors': errors}
    return response


def _first_message(errors) -> str:
    while isinstance(errors, (dict, list)) and errors:
        errors = next(iter(errors.values())) if isinstance(errors, dict) else errors[0]
    return str(errors) if errors else 'Invalid input.'


class CalendarDateField(serializers.DateField):
    """A date in a range that calendar arithmetic can handle. The year 9999 has no next month."""
    default_error_messages = {'range': 'Use a date between 1970 and 2100.'}

    def to_internal_value(self, value):
        parsed = super().to_internal_value(value)
        if not 1970 <= parsed.year <= 2100:
            self.fail('range')
        return parsed


class ModelSerializer(serializers.ModelSerializer):
    serializer_field_mapping = {**serializers.ModelSerializer.serializer_field_mapping, DateField: CalendarDateField}


class OwnedPrimaryKeyRelatedField(serializers.PrimaryKeyRelatedField):
    """
    A related object that must belong to the requesting user. Someone else's id
    gets the same "does not exist" error as one that was never issued.
    """
    def get_queryset(self):
        return super().get_queryset().filter(wallet=self.context['request'].user.get_wallet())


class WalletScopedMixin:
    """
    Restricts a viewset to the requesting user's wallet. Objects of other users
    are 404, so their existence is not revealed.
    """
    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, 'swagger_fake_view', False):
            return queryset.none()
        return queryset.filter(wallet=self.wallet)

    @property
    def wallet(self):
        return self.request.user.get_wallet()

    def perform_create(self, serializer):
        serializer.save(wallet=self.wallet)


def message(detail: str, **extra) -> Response:
    return Response({'detail': detail, **extra})
