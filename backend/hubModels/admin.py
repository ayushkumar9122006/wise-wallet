from django.contrib import admin

from .models import Account, CustomLabel, HubUser, RecurringTransaction, SavingPlan, Transaction, Wallet


@admin.register(HubUser)
class UserAdmin(admin.ModelAdmin):
    list_display = ('email', 'first_name', 'last_name', 'is_active', 'date_joined')
    search_fields = ('email',)
    # Passwords are changed by their owner or `manage.py changepassword`
    exclude = ('password',)
    readonly_fields = ('last_login', 'date_joined')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('title', 'wallet', 'type', 'date')
    list_filter = ('type',)
    raw_id_fields = ('wallet', 'account', 'transfer_account', 'label', 'recurring')


admin.site.register([Wallet, Account, CustomLabel, SavingPlan, RecurringTransaction])
