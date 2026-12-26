from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        BUDGET = 'BUDGET', 'Budget alert'
        RECURRING = 'RECURRING', 'Upcoming payment'
        GOAL = 'GOAL', 'Savings goal'
        SUMMARY = 'SUMMARY', 'Monthly summary'
        UNUSUAL = 'UNUSUAL', 'Unusual spending'

    class Level(models.TextChoices):
        INFO = 'INFO', 'Info'
        SUCCESS = 'SUCCESS', 'Success'
        WARNING = 'WARNING', 'Warning'
        CRITICAL = 'CRITICAL', 'Critical'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    kind = models.CharField(max_length=9, choices=Kind.choices)
    level = models.CharField(max_length=8, choices=Level.choices, default=Level.INFO)
    title = models.CharField(max_length=140)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=100, blank=True, help_text='Path inside the app')
    dedupe_key = models.CharField(max_length=100, help_text='Identifies the event, so it is announced once')
    read_at = models.DateTimeField(null=True, blank=True)
    emailed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['user', 'read_at'], name='notification_unread_idx')]
        constraints = [models.UniqueConstraint(fields=['user', 'dedupe_key'], name='notification_once')]
