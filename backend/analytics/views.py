from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from core.periods import CALENDAR, user_today

from . import forecasting, services

PERIOD_PARAMETERS = [
    OpenApiParameter('period', enum=list(CALENDAR), description='Calendar period, default month'),
    OpenApiParameter('date', OpenApiTypes.DATE, description='Any day in the period, default today'),
    OpenApiParameter('start', OpenApiTypes.DATE, description='Use with end instead of period'),
    OpenApiParameter('end', OpenApiTypes.DATE),
]


class DashboardView(APIView):
    @extend_schema(parameters=PERIOD_PARAMETERS, responses=OpenApiTypes.OBJECT)
    def get(self, request):
        name, period = services.resolve_period(request.query_params, user_today(request.user))
        return Response(services.dashboard(request.user, name, period))


class InsightsView(APIView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.insights(request.user))


class TrendsView(APIView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.trends(request.user.get_wallet(), user_today(request.user)))


class ForecastView(APIView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(forecasting.forecast(request.user.get_wallet(), user_today(request.user)))


class UnusualView(APIView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.unusual_transactions(request.user.get_wallet(), user_today(request.user)))
