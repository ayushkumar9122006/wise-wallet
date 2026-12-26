from django.urls import path
from rest_framework.routers import DefaultRouter

from accounts import views as accounts
from ai_assistant.views import ConversationViewSet
from analytics import views as analytics
from budgets.views import BudgetViewSet
from notifications.views import NotificationViewSet, SyncView
from receipts.views import ReceiptViewSet
from recurring.views import RecurringViewSet
from reports import views as reports
from savings.views import GoalViewSet
from transactions.views import CategoryViewSet, TransactionViewSet

router = DefaultRouter()
router.register('accounts', accounts.FinancialAccountViewSet, 'account')
router.register('categories', CategoryViewSet, 'category')
router.register('transactions', TransactionViewSet, 'transaction')
router.register('recurring', RecurringViewSet, 'recurring')
router.register('budgets', BudgetViewSet, 'budget')
router.register('goals', GoalViewSet, 'goal')
router.register('receipts', ReceiptViewSet, 'receipt')
router.register('assistant', ConversationViewSet, 'assistant')
router.register('notifications', NotificationViewSet, 'notification')

urlpatterns = [
    path('auth/register/', accounts.RegisterView.as_view()),
    path('auth/login/', accounts.LoginView.as_view()),
    path('auth/refresh/', accounts.RefreshView.as_view()),
    path('auth/logout/', accounts.LogoutView.as_view()),
    path('auth/me/', accounts.ProfileView.as_view()),
    path('auth/password/', accounts.PasswordView.as_view()),
    path('dashboard/', analytics.DashboardView.as_view()),
    path('analytics/insights/', analytics.InsightsView.as_view()),
    path('analytics/trends/', analytics.TrendsView.as_view()),
    path('analytics/forecast/', analytics.ForecastView.as_view()),
    path('analytics/unusual/', analytics.UnusualView.as_view()),
    path('reports/', reports.ReportView.as_view()),
    path('reports/export/', reports.ReportExportView.as_view()),
    path('sync/', SyncView.as_view()),
    *router.urls,
]
