from django.urls import path

from . import views

urlpatterns = [
    path('', views.get_routes),
    path('token/', views.LegacyLoginView.as_view()),
    path('token/refresh/', views.LegacyRefreshView.as_view()),
    path('register/', views.LegacyRegisterView.as_view()),
    path('wallet/', views.WalletAPIView.as_view()),
    path('labels/', views.LabelAPIView.as_view()),
    path('label/', views.LabelAPIView.as_view()),
    path('labels/<int:label_pk>', views.LabelAPIView.as_view()),
    # The old frontend called this path, which did not exist
    path('label/<int:label_pk>', views.LabelAPIView.as_view()),
    path('savingplans/', views.SavingPlanListView.as_view()),
    path('transactions/', views.TransactionListView.as_view()),
    path('transaction/', views.TransactionAPIView.as_view()),
    path('transaction/<int:transaction_pk>', views.TransactionAPIView.as_view()),
    path('import/', views.ImportInvoicesAPIView.as_view()),
]
