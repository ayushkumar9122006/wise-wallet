import django_filters as filters
from django.db.models import Q

from hubModels.models import Transaction


class TransactionFilter(filters.FilterSet):
    search = filters.CharFilter(method='by_text', label='Title, notes or category')
    start = filters.DateFilter(field_name='date', lookup_expr='gte')
    end = filters.DateFilter(field_name='date', lookup_expr='lte')
    min_amount = filters.NumberFilter(field_name='value', lookup_expr='gte')
    max_amount = filters.NumberFilter(field_name='value', lookup_expr='lte')
    account = filters.NumberFilter(method='by_account', label='Either side of a transfer')
    category = filters.NumberFilter(method='by_category', label='Includes subcategories')
    uncategorised = filters.BooleanFilter(field_name='label', lookup_expr='isnull')
    needs_review = filters.BooleanFilter(field_name='imported')
    ordering = filters.OrderingFilter(fields=[('date', 'date'), ('value', 'amount'), ('title', 'title')])

    class Meta:
        model = Transaction
        fields = ['type', 'payment_method', 'is_refund', 'recurring']

    def by_text(self, queryset, name, value):
        return queryset.filter(Q(title__icontains=value) | Q(notes__icontains=value) | Q(label__name__icontains=value))

    def by_account(self, queryset, name, value):
        return queryset.filter(Q(account=value) | Q(transfer_account=value))

    def by_category(self, queryset, name, value):
        return queryset.filter(Q(label=value) | Q(label__parent=value))

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        # Ties need an order of their own, or rows repeat and vanish between pages. The
        # default is spelled out because Django drops Meta.ordering from grouped queries.
        return queryset.order_by(*(queryset.query.order_by or ['-date']), '-id')
