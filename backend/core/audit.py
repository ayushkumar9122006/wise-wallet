from rest_framework.throttling import BaseThrottle

from .models import AuditEvent


def record(request, action: str, user=None, **metadata) -> None:
    """Metadata is for counts and formats. Never put amounts or tokens in it."""
    if user is None and request.user.is_authenticated:
        user = request.user
    ip = BaseThrottle().get_ident(request)  # honours NUM_PROXIES
    AuditEvent.objects.create(user=user, action=action, ip_address=_valid_ip(ip), metadata=metadata)


def _valid_ip(value):
    import ipaddress
    try:
        return str(ipaddress.ip_address(value))
    except (ValueError, TypeError):
        return None
