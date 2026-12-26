from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    """
    Security-relevant actions. Holds no amounts or transaction details.
    Survives deletion of the user, so an account's removal is itself recorded.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    action = models.CharField(max_length=40)
    ip_address = models.GenericIPAddressField(null=True)
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', '-created_at'], name='audit_user_idx')]

    def __str__(self):
        return f'{self.action} at {self.created_at:%Y-%m-%d %H:%M}'
