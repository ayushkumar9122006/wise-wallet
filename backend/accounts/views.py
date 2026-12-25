import hashlib

from django.db import transaction
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import exceptions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from core import audit, ledger
from core.api import WalletScopedMixin
from hubModels.models import Account

from . import session
from .serializers import (
    AccountSerializer,
    BalanceSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
    UserSerializer,
)

AccessSerializer = inline_serializer('Session', {'access': serializers.CharField(), 'user': UserSerializer()})


class LoginAccountThrottle(SimpleRateThrottle):
    """Limits guesses against one account even when they come from many addresses."""
    scope = 'login_account'

    def get_cache_key(self, request, view):
        email = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        return self.cache_format % {'scope': self.scope, 'ident': hashlib.sha256(email.encode()).hexdigest()}


def session_response(user, code=status.HTTP_200_OK):
    refresh = session.issue(user)
    data = {'access': str(refresh.access_token), 'user': UserSerializer(user).data}
    return session.set_cookie(Response(data, status=code), refresh)


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'register'

    @extend_schema(request=RegisterSerializer, responses={201: AccessSerializer}, tags=['auth'])
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit.record(request, 'register', user=user)
        return session_response(user, status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    serializer_class = TokenObtainPairSerializer
    throttle_scope = 'login'
    throttle_classes = [ScopedRateThrottle, LoginAccountThrottle]

    @extend_schema(responses={200: AccessSerializer}, tags=['auth'])
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except exceptions.AuthenticationFailed:
            audit.record(request, 'login_failed')
            raise exceptions.AuthenticationFailed('Email or password is incorrect.') from None
        audit.record(request, 'login', user=serializer.user)
        return session_response(serializer.user)


def rotate(request) -> tuple[str, str]:
    """Swap the cookie's refresh token for a new pair. The old one stops working."""
    raw = request.COOKIES.get(session.CONFIG['AUTH_COOKIE'])
    if not raw:
        raise InvalidToken('Not signed in.')
    serializer = TokenRefreshSerializer(data={'refresh': raw})
    try:
        if not session.matches_password(RefreshToken(raw)):
            raise InvalidToken('Your password has changed. Please sign in again.')
        serializer.is_valid(raise_exception=True)
    except TokenError as error:
        raise InvalidToken(error.args[0]) from None
    return serializer.validated_data['access'], serializer.validated_data['refresh']


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'refresh'

    def get_authenticate_header(self, request):
        return 'Bearer'  # Without this DRF turns 401 into 403

    @extend_schema(request=None, responses=inline_serializer('Access', {'access': serializers.CharField()}), tags=['auth'])
    def post(self, request):
        access, refresh = rotate(request)
        return session.set_cookie(Response({'access': access}), refresh)


class LogoutView(APIView):
    # Public, so that an expired access token cannot stop someone signing out
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses={204: None}, tags=['auth'])
    def post(self, request):
        session.revoke(request)
        return session.clear_cookie(Response(status=status.HTTP_204_NO_CONTENT))


class ProfileView(APIView):
    @extend_schema(responses=UserSerializer, tags=['auth'])
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=UserSerializer, responses=UserSerializer, tags=['auth'])
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(request=inline_serializer('DeleteAccount', {'password': serializers.CharField()}),
                   responses={204: None}, tags=['auth'])
    def delete(self, request):
        """Permanently deletes the user and everything they recorded."""
        if not request.user.check_password(request.data.get('password', '')):
            raise exceptions.ValidationError({'password': 'That is not your password.'})
        with transaction.atomic():
            wallet = request.user.get_wallet()
            # Rows that protect accounts go first
            wallet.transactions.all().delete()
            wallet.recurring.all().delete()
            # Recorded before the delete, which then clears the user from the entry
            audit.record(request, 'account_deleted')
            request.user.delete()
        return session.clear_cookie(Response(status=status.HTTP_204_NO_CONTENT))


class PasswordView(APIView):
    throttle_scope = 'password'

    @extend_schema(request=PasswordChangeSerializer, responses=AccessSerializer, tags=['auth'])
    def post(self, request):
        """Changes the password and signs out every other session."""
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        session.revoke(request)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        audit.record(request, 'password_changed')
        return session_response(request.user)


class FinancialAccountViewSet(WalletScopedMixin, viewsets.ModelViewSet):
    queryset = Account.objects.select_related('wallet')
    serializer_class = AccountSerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'list':
            context['balances'] = ledger.account_balances(self.wallet)
        return context

    def perform_destroy(self, account):
        if account.is_default:
            raise exceptions.ValidationError('The default account cannot be deleted.')
        super().perform_destroy(account)  # 409 if it has transactions

    @extend_schema(request=BalanceSerializer, responses=AccountSerializer)
    @action(detail=True, methods=['post'], url_path='set-balance')
    def set_balance(self, request, pk=None):
        """Correct the balance without recording income or spending."""
        account = self.get_object()
        serializer = BalanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ledger.set_balance(account, serializer.validated_data['balance'])
        audit.record(request, 'balance_corrected', account=account.pk)
        return Response(self.get_serializer(account).data)
