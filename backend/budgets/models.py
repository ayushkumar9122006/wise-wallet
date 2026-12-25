from django.db import models
from django.db.models import F, Q

from hubModels.models import CustomLabel, Wallet


class Budget(models.Model):
    class Period(models.TextChoices):
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        CUSTOM = 'CUSTOM', 'Custom dates'

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='budgets')
    name = models.CharField(max_length=60)
    # Empty means all spending. Subcategories count towards their parent's budget.
    category = models.ForeignKey(CustomLabel, on_delete=models.CASCADE, null=True, blank=True, related_name='budgets')
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    period = models.CharField(max_length=7, choices=Period.choices, default=Period.MONTHLY)
    start_date = models.DateField(help_text='Rollover accumulates from the period containing this date')
    end_date = models.DateField(null=True, blank=True)
    rollover = models.BooleanField(default=False, help_text='Carry unspent money into the next period')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name='budget_amount_positive'),
            models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=F('start_date')),
                                   name='budget_ends_after_start'),
            models.CheckConstraint(condition=~Q(period='CUSTOM') | Q(end_date__isnull=False),
                                   name='budget_custom_has_end'),
        ]

    def __str__(self):
        return self.name
