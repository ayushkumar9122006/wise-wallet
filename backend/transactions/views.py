from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from core import audit
from core.api import OwnedPrimaryKeyRelatedField, WalletScopedMixin, message
from hubModels.models import Account, CustomLabel, Transaction

from . import exporting, importing, invoices
from .filters import TransactionFilter
from .serializers import CategorySerializer, TransactionSerializer
from .services import find_duplicates

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
PREVIEW_ROWS = 200


class CategoryViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    """Deleting a category keeps its transactions, which become uncategorised."""
    queryset = CustomLabel.objects.select_related('parent')
    serializer_class = CategorySerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None


def limited_file(file):
    if file.size > settings.MAX_UPLOAD_BYTES:
        raise serializers.ValidationError('The file is larger than 5 MB.')
    return file


class CsvImportSerializer(serializers.Serializer):
    file = serializers.FileField(validators=[limited_file])
    account = OwnedPrimaryKeyRelatedField(queryset=Account.objects.all(), required=False)
    date_format = serializers.ChoiceField(choices=list(importing.DATE_FORMATS), default='YMD')
    decimal_separator = serializers.ChoiceField(choices=['.', ','], default='.')
    skip_duplicates = serializers.BooleanField(default=True)
    dry_run = serializers.BooleanField(default=True)


class InvoiceImportSerializer(serializers.Serializer):
    files = serializers.ListField(child=serializers.FileField(validators=[limited_file]), min_length=1, max_length=20)
    institution = serializers.ChoiceField(choices=list(invoices.PARSERS))
    type = serializers.ChoiceField(choices=['EXPENSE', 'EARNING'], default='EXPENSE')
    affects_balance = serializers.BooleanField(default=True)


class TransactionViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    throttle_scope = None  # overridden per action
    queryset = Transaction.objects.select_related('account', 'transfer_account', 'label__parent')
    serializer_class = TransactionSerializer
    filterset_class = TransactionFilter
    http_method_names = ['get', 'post', 'patch', 'delete']

    def get_queryset(self):
        return super().get_queryset().annotate(receipt_count=Count('receipts'))

    @extend_schema(parameters=[OpenApiParameter('allow_duplicate', OpenApiTypes.BOOL)])
    def create(self, request, *args, **kwargs):
        """Returns 409 with the matches if this looks like one already saved, unless ``allow_duplicate=true``."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if request.query_params.get('allow_duplicate') != 'true':
            data = serializer.validated_data
            matches = find_duplicates(self.wallet, date=data['date'], value=data['value'], type=data['type'],
                                      title=data['title'])[:3]
            if matches:
                return Response({
                    'detail': 'You already have a transaction with this title, amount and date.',
                    'code': 'duplicate',
                    'duplicates': self.get_serializer(matches, many=True).data,
                }, status=409)
        self.perform_create(serializer)
        return Response(serializer.data, status=201)

    @extend_schema(parameters=[OpenApiParameter('file_format', enum=['csv', 'xlsx'])],
                   responses={200: OpenApiTypes.BINARY})
    @action(detail=False)
    def export(self, request):
        """Downloads everything matching the current filters."""
        queryset = self.filter_queryset(self.get_queryset())
        kind = 'xlsx' if request.query_params.get('file_format') == 'xlsx' else 'csv'
        content = exporting.to_xlsx(queryset) if kind == 'xlsx' else exporting.to_csv(queryset)
        audit.record(request, 'transactions_exported', format=kind)
        return HttpResponse(content, content_type=XLSX if kind == 'xlsx' else 'text/csv; charset=utf-8', headers={
            'Content-Disposition': f'attachment; filename="wisewallet-transactions.{kind}"'})

    @extend_schema(request=CsvImportSerializer, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='import', parser_classes=[MultiPartParser],
            throttle_scope='import', filterset_class=None)
    def import_csv(self, request):
        """Previews a CSV file, or saves it when ``dry_run=false``."""
        serializer = CsvImportSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        options = serializer.validated_data
        rows = importing.read(
            self.wallet, options['file'].read(), account=options.get('account') or self.wallet.default_account,
            date_format=options['date_format'], decimal_separator=options['decimal_separator'])
        created = 0
        if not options['dry_run']:
            created = importing.save(self.wallet, rows, skip_duplicates=options['skip_duplicates'])
            audit.record(request, 'transactions_imported', count=created)
        return Response({
            'total': len(rows),
            'valid': sum(not r.error for r in rows),
            'invalid': sum(bool(r.error) for r in rows),
            'duplicates': sum(r.duplicate for r in rows),
            'created': created,
            'rows': [{
                'line': r.line, 'error': r.error, 'duplicate': r.duplicate, 'title': r.values.get('title', ''),
                'date': r.values.get('date'), 'type': r.values.get('type'), 'category': r.category,
                'amount': str(r.values['value']) if 'value' in r.values else None,
            } for r in rows[:PREVIEW_ROWS]],
        })

    @extend_schema(request=InvoiceImportSerializer, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='import-invoices', parser_classes=[MultiPartParser],
            throttle_scope='import', filterset_class=None)
    def import_invoices(self, request):
        """Reads PIX receipts. The results are marked as needing review."""
        serializer = InvoiceImportSerializer(data={
            **request.data.dict(), 'files': request.FILES.getlist('files')})
        serializer.is_valid(raise_exception=True)
        options = serializer.validated_data
        count = import_invoice_files(self.wallet, options['files'], options['institution'], type_=options['type'],
                                     affects_balance=options['affects_balance'])
        return message(f'{count} imported. Please review them.', created=count)


@transaction.atomic
def import_invoice_files(wallet, files, institution, *, type_, affects_balance) -> int:
    """All or nothing, so retrying after an unreadable file does not duplicate the others."""
    parsed = [invoices.read(file, institution) for file in files]
    account = wallet.default_account
    Transaction.objects.bulk_create([
        Transaction(wallet=wallet, account=account, title=f'PIX payment ({institution})', type=type_,
                    update_wallet=affects_balance, imported=True, **data)
        for data in parsed
    ])
    return len(parsed)
