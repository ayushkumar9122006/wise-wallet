from django.http import HttpResponse
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from analytics.services import resolve_period
from analytics.views import PERIOD_PARAMETERS
from core import audit
from core.periods import user_today
from transactions.views import XLSX

from . import services


class ReportView(APIView):
    @extend_schema(parameters=PERIOD_PARAMETERS, responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.summary(request.user, *resolve_period(request.query_params, user_today(request.user))))


class ReportExportView(APIView):
    @extend_schema(parameters=PERIOD_PARAMETERS, responses={200: OpenApiTypes.BINARY})
    def get(self, request):
        """An Excel workbook with a summary, categories and transactions."""
        name, period = resolve_period(request.query_params, user_today(request.user))
        content = services.to_xlsx(request.user, name, period)
        audit.record(request, 'report_exported')
        return HttpResponse(content, content_type=XLSX, headers={
            'Content-Disposition': f'attachment; filename="wisewallet-{period.start}-{period.end}.xlsx"'})
