from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.api import WalletScopedMixin
from core.periods import user_today
from hubModels.models import RecurringTransaction

from . import services
from .serializers import RecurringSerializer


class RecurringViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    """Deleting a schedule keeps the transactions it already created."""
    queryset = RecurringTransaction.objects.select_related('account', 'label', 'wallet')
    serializer_class = RecurringSerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None

    @extend_schema(request=None)
    @action(detail=True, methods=['post'])
    def pause(self, request, pk=None):
        schedule = self.get_object()
        schedule.is_active = False
        schedule.save(update_fields=['is_active'])
        return Response(self.get_serializer(schedule).data)

    @extend_schema(request=None)
    @action(detail=True, methods=['post'])
    def resume(self, request, pk=None):
        """Continues from today. Dates missed while paused are not created."""
        schedule = self.get_object()
        schedule.is_active = True
        schedule.save(update_fields=['is_active'])
        services.reschedule(schedule, user_today(request.user))
        return Response(self.get_serializer(schedule).data)

    @extend_schema(parameters=[OpenApiParameter('days', int)], responses=OpenApiTypes.OBJECT)
    @action(detail=False)
    def upcoming(self, request):
        days = request.query_params.get('days', '30')
        days = min(int(days), 366) if days.isdigit() else 30
        return Response({'items': services.upcoming(self.wallet, user_today(request.user), days),
                         **services.commitments(self.wallet)})
