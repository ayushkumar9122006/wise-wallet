from django.db import models
from django.db.models import Q

from hubModels.models import SavingPlan


class SavingsContribution(models.Model):
    """Money actually set aside. Negative amounts are withdrawals."""
    plan = models.ForeignKey(SavingPlan, on_delete=models.CASCADE, related_name='contributions')
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    date = models.DateField()
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']
        constraints = [models.CheckConstraint(condition=~Q(amount=0), name='contribution_not_zero')]
