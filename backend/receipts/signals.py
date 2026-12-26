from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Receipt


@receiver(post_delete, sender=Receipt)
def remove_file(sender, instance, **kwargs):
    """After commit, so a rolled-back delete does not lose the image."""
    if instance.image:
        transaction.on_commit(lambda: instance.image.delete(save=False))
