import uuid

from django.db import models

from hubModels.models import Transaction, Wallet


def _upload_path(receipt, filename):
    # The client's filename is never used on disk. Images are always re-encoded as JPEG.
    return f'receipts/{receipt.wallet_id}/{uuid.uuid4().hex}.jpg'


class Receipt(models.Model):
    """An image attached to a transaction, or scanned and waiting to become one."""
    class Status(models.TextChoices):
        ATTACHED = 'ATTACHED', 'Attached without scanning'
        SCANNED = 'SCANNED', 'Scanned, awaiting review'
        UNREADABLE = 'UNREADABLE', 'Nothing could be read'
        CONFIRMED = 'CONFIRMED', 'Reviewed and saved'

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='receipts')
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, null=True, blank=True,
                                    related_name='receipts')
    image = models.ImageField(upload_to=_upload_path)
    original_name = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices)
    extracted = models.JSONField(default=dict, help_text='Unverified OCR output')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
