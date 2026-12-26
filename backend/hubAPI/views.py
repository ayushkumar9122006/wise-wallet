"""
The original API, kept so that existing clients continue to work.

New code should use /api/v1/. Response shapes are unchanged, with one deliberate
exception: the refresh endpoint no longer puts the refresh token in the body.
"""
from datetime import date, timedelta

from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import session
from accounts.serializers import BalanceSerializer, RegisterSerializer
from accounts.views import LoginView, RefreshView, rotate
from core import ledger
from core.periods import month_of, user_today
from hubModels.models import CustomLabel
from transactions.serializers import CategorySerializer, TransactionSerializer
from transactions.views import import_invoice_files, limited_file

LEGACY_DATE = '%m-%d-%Y'


def success(message):
    return Response({'success': True, 'message': message})


@extend_schema(exclude=True)
class LegacyAPIView(APIView):
    """Errors on this API carry ``success`` and ``message``."""
    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if isinstance(response.data, dict) and 'message' not in response.data:
            response.data.update(success=False, message=str(response.data.get('detail', '')))
        return response

    @property
    def wallet(self):
        return self.request.user.get_wallet()


def label_data(label):
    return {'id': label.pk, 'name': label.name, 'color': label.color} if label else None


def transaction_data(t):
    return {
        'id': t.pk, 'value': str(-t.value if t.is_refund else t.value), 'date': t.date.strftime(LEGACY_DATE),
        'type': t.type, 'title': t.title, 'label': label_data(t.label), 'recurrent': False, 'amount': None,
        'duration': None, 'imported': t.imported,
    }


@extend_schema(exclude=True)
class LegacyLoginView(LoginView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        response.data = {'access': response.data['access']}
        return response


@extend_schema(exclude=True)
class LegacyRefreshView(RefreshView):
    def post(self, request):
        try:
            access, refresh = rotate(request)
        except exceptions.APIException as error:
            return Response({'error': str(error.detail)}, status=403)
        return session.set_cookie(Response({'access_token': access}), refresh)


@extend_schema(exclude=True)
class LegacyRegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'register'

    def post(self, request):
        serializer = RegisterSerializer(data={
            'first_name': request.data.get('firstName'), 'last_name': request.data.get('lastName') or '',
            'email': request.data.get('email'), 'password': request.data.get('password')})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response('ok')


class WalletAPIView(LegacyAPIView):
    def get(self, request):
        month = month_of(user_today(request.user))
        totals = ledger.totals(self.wallet.transactions.between(month.start, month.end))
        return Response({
            'current_amount': str(ledger.net_worth(self.wallet)['total_balance']),
            'monthly_earnings': totals.income,
            'monthly_expenses': totals.expense,
            'labels': [label_data(label) for label in self.wallet.labels.all()],
        })

    def put(self, request):
        serializer = BalanceSerializer(data={'balance': request.data})
        if not serializer.is_valid():
            return Response({'success': False, 'message': 'Entered value needs to be a number. Please try again.'},
                            status=422)
        # "Balance" here is the total; the difference goes to the default account
        account = self.wallet.default_account
        others = ledger.net_worth(self.wallet)['total_balance'] - ledger.account_balances(self.wallet)[account.pk]
        ledger.set_balance(account, serializer.validated_data['balance'] - others)
        return success("Wallet's balance successfully updated!")


class TransactionAPIView(LegacyAPIView):
    def post(self, request):
        data = request.data
        if data.get('recurrent'):
            raise exceptions.ValidationError('Create recurring transactions with /api/v1/recurring/.')
        when = parse_datetime(str(data.get('date', '')))
        if when is None:
            raise exceptions.ValidationError({'date': 'Use an ISO 8601 date and time.'})
        label = data.get('label') or {}
        serializer = TransactionSerializer(context={'request': request}, data={
            'title': data.get('title'), 'type': data.get('type'), 'amount': data.get('value'),
            'date': when.date(), 'category': label.get('id') or None,
            'affects_balance': bool(data.get('updateWallet', False)),
        })
        serializer.is_valid(raise_exception=True)
        serializer.save(wallet=self.wallet)
        return success('Transaction created with success!')

    def delete(self, request, transaction_pk):
        get_object_or_404(self.wallet.transactions, pk=transaction_pk).delete()
        return success('Transaction deleted with success!')


class TransactionListView(LegacyAPIView):
    def get(self, request):
        """chart_type: 0 rows, 1 expenses per day, 2 expenses per label."""
        params = request.query_params
        try:
            start, end = (date.fromisoformat(params[k]) if params.get(k) else None for k in ('start_date', 'end_date'))
            limit, chart_type = int(params.get('limit') or 0), int(params.get('chart_type') or 0)
        except ValueError:
            raise exceptions.ValidationError('Dates must be YYYY-MM-DD, and limit and chart_type whole numbers.') from None
        rows = self.wallet.transactions.select_related('label')
        if start and end:
            rows = rows.between(start, end)

        if chart_type == 1:
            if not (start and end) or not 0 <= (end - start).days <= 3660:
                raise exceptions.ValidationError('This chart needs start_date and end_date, at most ten years apart.')
            by_day = ledger.totals_by(rows, 'date')
            days = (start + timedelta(days=n) for n in range((end - start).days + 1))
            return Response([{'date': d.strftime(LEGACY_DATE), 'value': by_day[d].expense if d in by_day else 0}
                             for d in days])
        if chart_type == 2:
            return Response([
                {'label_name': c['name'], 'label_color': c['color'], 'value': c['total']}
                for c in ledger.spending_by_category(rows) if c['category_id']])
        if limit > 0:
            rows = rows[:limit]
        return Response([transaction_data(t) for t in rows])


class LabelAPIView(LegacyAPIView):
    def get(self, request):
        return Response([label_data(label) for label in self.wallet.labels.all()])

    def post(self, request):
        serializer = CategorySerializer(context={'request': request}, data={
            'name': request.data.get('name'), 'color': request.data.get('color'), 'kind': CustomLabel.ANY})
        serializer.is_valid(raise_exception=True)
        serializer.save(wallet=self.wallet)
        return success('Label created with success!')

    def delete(self, request, label_pk):
        get_object_or_404(self.wallet.labels, pk=label_pk).delete()
        return success('Label deleted with success!')


class SavingPlanListView(LegacyAPIView):
    def get(self, request):
        return Response([{
            'title': p.title, 'amount': str(p.amount), 'active': p.active, 'goal_date': p.goal_date,
            'description': p.description} for p in self.wallet.saving_plans.all()])


class ImportInvoicesAPIView(LegacyAPIView):
    throttle_scope = 'import'

    def post(self, request):
        files = [limited_file(f) for f in request.FILES.getlist('files[]')[:20]]
        type_ = request.query_params.get('type') or None
        if type_ not in (None, 'EXPENSE', 'EARNING'):
            raise exceptions.ValidationError({'type': 'Use EXPENSE or EARNING.'})
        import_invoice_files(
            self.wallet, files, request.query_params.get('institution'), type_=type_,
            affects_balance=bool(type_) and request.query_params.get('updateWallet') in ('1', 'true'))
        return success('Invoices were successfully imported. Please finish updating your transactions.')


@extend_schema(exclude=True)
@api_view(['GET'])
@permission_classes([AllowAny])
def get_routes(request):
    return Response(['/api/token', '/api/token/refresh', '/api/register', '/api/wallet', '/api/savingplans',
                     '/api/transactions', '/api/transaction', '/api/v1/', '/api/docs/'])
