"""
Browser sessions. The access token is returned in the body and kept in memory;
the refresh token only ever travels in an httpOnly cookie.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

CONFIG = settings.SIMPLE_JWT


def issue(user) -> RefreshToken:
    return RefreshToken.for_user(user)


def matches_password(token: RefreshToken) -> bool:
    """
    Whether the password is still the one the session began with. The library
    checks this for access tokens but not when it renews them.
    """
    user = get_user_model().objects.filter(pk=token.get(api_settings.USER_ID_CLAIM)).first()
    return user is not None and token.get(api_settings.REVOKE_TOKEN_CLAIM) == get_md5_hash_password(user.password)


def set_cookie(response, refresh: str):
    response.set_cookie(
        CONFIG['AUTH_COOKIE'], str(refresh),
        max_age=int(CONFIG['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        path=CONFIG['AUTH_COOKIE_PATH'],
        secure=CONFIG['AUTH_COOKIE_SECURE'],
        httponly=CONFIG['AUTH_COOKIE_HTTP_ONLY'],
        samesite=CONFIG['AUTH_COOKIE_SAMESITE'],
    )
    return response


def clear_cookie(response):
    response.delete_cookie(CONFIG['AUTH_COOKIE'], path=CONFIG['AUTH_COOKIE_PATH'],
                           samesite=CONFIG['AUTH_COOKIE_SAMESITE'])
    return response


def revoke(request) -> None:
    """Blacklist the refresh token in the request's cookie, if it is still valid."""
    raw = request.COOKIES.get(CONFIG['AUTH_COOKIE'])
    if raw:
        try:
            RefreshToken(raw).blacklist()
        except TokenError:
            pass  # Already expired or revoked: nothing left to end
