from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.api import WalletScopedMixin
from core.periods import user_today

from . import services
from .models import Budget
from .serializers import BudgetSerializer


class BudgetViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    queryset = Budget.objects.select_related('category', 'wallet')
    serializer_class = BudgetSerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None

    def list(self, request, *args, **kwargs):
        budgets = list(self.get_queryset())
        statuses = services.statuses(self.wallet, user_today(request.user), budgets)
        context = {**self.get_serializer_context(), 'statuses': {s.budget.pk: s for s in statuses}}
        return Response(BudgetSerializer(budgets, many=True, context=context).data)

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @action(detail=False)
    def recommendations(self, request):
        return Response(services.recommendations(self.wallet, user_today(request.user)))
