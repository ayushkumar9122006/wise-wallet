from django.db import transaction
from django.db.models import Sum
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import exceptions, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from core.api import WalletScopedMixin
from core.money import money
from core.periods import user_today
from hubModels.models import SavingPlan

from . import services
from .serializers import ContributionSerializer, GoalSerializer


class GoalViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    queryset = SavingPlan.objects.all()
    serializer_class = GoalSerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None

    def list(self, request, *args, **kwargs):
        statuses = services.statuses(self.get_queryset(), user_today(request.user))
        context = {**self.get_serializer_context(), 'statuses': {s.plan.pk: s for s in statuses}}
        return Response(GoalSerializer([s.plan for s in statuses], many=True, context=context).data)

    @extend_schema(methods=['GET'], responses=ContributionSerializer(many=True))
    @extend_schema(methods=['POST'], request=ContributionSerializer, responses={201: GoalSerializer})
    @action(detail=True, methods=['get', 'post'])
    def contributions(self, request, pk=None):
        """Records money set aside. A negative amount is a withdrawal."""
        plan = self.get_object()
        if request.method == 'GET':
            return Response(ContributionSerializer(plan.contributions.all()[:200], many=True).data)
        serializer = ContributionSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            # Locked so that two withdrawals cannot both pass the check
            SavingPlan.objects.select_for_update().get(pk=plan.pk)
            self._check_not_negative(plan, serializer.validated_data['amount'])
            serializer.save(plan=plan)
        return Response(self.get_serializer(plan).data, status=201)

    @extend_schema(responses=GoalSerializer, parameters=[
        OpenApiParameter('contribution_pk', int, OpenApiParameter.PATH)])
    @action(detail=True, methods=['delete'], url_path=r'contributions/(?P<contribution_pk>\d+)')
    def remove_contribution(self, request, pk=None, contribution_pk=None):
        plan = self.get_object()
        with transaction.atomic():
            SavingPlan.objects.select_for_update().get(pk=plan.pk)
            contribution = get_object_or_404(plan.contributions, pk=contribution_pk)
            self._check_not_negative(plan, -contribution.amount)
            contribution.delete()
        return Response(self.get_serializer(plan).data)

    @staticmethod
    def _check_not_negative(plan, change):
        saved = money(plan.contributions.aggregate(total=Sum('amount'))['total'])
        if saved + change < 0:
            raise exceptions.ValidationError({'amount': f'Only {saved} is saved in this goal.'})

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @action(detail=False, url_path='emergency-fund')
    def emergency_fund(self, request):
        return Response(services.emergency_fund(self.wallet, user_today(request.user)))
