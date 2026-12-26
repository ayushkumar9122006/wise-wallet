from django.db import transaction
from django.http import FileResponse
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import exceptions, mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from core.api import OwnedPrimaryKeyRelatedField, WalletScopedMixin
from hubModels.models import Transaction
from transactions.serializers import TransactionSerializer
from transactions.views import limited_file

from . import ocr, services
from .models import Receipt


class ReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = ('id', 'transaction', 'original_name', 'status', 'extracted', 'created_at')


class UploadSerializer(serializers.Serializer):
    image = serializers.FileField(validators=[limited_file])


class AttachSerializer(UploadSerializer):
    transaction = OwnedPrimaryKeyRelatedField(queryset=Transaction.objects.all())


class ReceiptViewSet(WalletScopedMixin, mixins.ListModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    throttle_scope = None  # overridden per action
    queryset = Receipt.objects.all()
    serializer_class = ReceiptSerializer
    parser_classes = [MultiPartParser, JSONParser]
    filterset_fields = ['transaction', 'status']

    @extend_schema(request=AttachSerializer, responses={201: ReceiptSerializer})
    def create(self, request):
        """Attaches an image to an existing transaction."""
        serializer = AttachSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        target, upload = serializer.validated_data['transaction'], serializer.validated_data['image']
        if target.receipts.count() >= 10:
            raise exceptions.ValidationError('A transaction can have up to 10 attachments.')
        receipt = services.store(self.wallet, services.load_image(upload), upload.name, transaction=target,
                                 status=Receipt.Status.ATTACHED)
        return Response(self.get_serializer(receipt).data, status=201)

    @extend_schema(request=UploadSerializer, responses={201: ReceiptSerializer})
    @action(detail=False, methods=['post'], throttle_scope='ocr')
    def scan(self, request):
        """Reads a receipt. Nothing is added to the ledger until it is confirmed."""
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data['image']
        receipt = services.scan(request.user, services.load_image(upload), upload.name)
        return Response(self.get_serializer(receipt).data, status=201)

    @extend_schema(request=TransactionSerializer, responses={201: TransactionSerializer})
    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """Saves the values the user reviewed, which may differ from what was read."""
        self.get_object()
        serializer = TransactionSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            # Locked, so a double click cannot create two transactions
            receipt = self.get_queryset().select_for_update().get(pk=pk)
            if receipt.transaction_id:
                raise exceptions.ValidationError('This receipt has already been saved.')
            receipt.transaction = serializer.save(wallet=self.wallet)
            receipt.status = Receipt.Status.CONFIRMED
            receipt.save(update_fields=['transaction', 'status'])
        return Response(serializer.data, status=201)

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    @action(detail=True)
    def image(self, request, pk=None):
        return FileResponse(self.get_object().image.open('rb'), content_type='image/jpeg',
                            headers={'Cache-Control': 'private, max-age=3600'})

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @action(detail=False)
    def capabilities(self, request):
        return Response({'ocr': ocr.available()})
