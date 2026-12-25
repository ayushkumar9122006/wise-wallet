"""Settings for the test suite: ``python manage.py test --settings=hubSettings.settings_test``."""
import os
import tempfile

os.environ.setdefault('SECRET_KEY', 'only-for-tests-only-for-tests-only-for-tests-only-for-tests')
# The production defaults, whatever backend/.env says. No key, so tests never call an outside service.
os.environ.update(AI_API_KEY='', DEBUG='False', COOKIE_SECURE='True', BEHIND_TLS_PROXY='False', REDIS_URL='')

from .settings import *  # noqa: E402, F403

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']  # Speed
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
MEDIA_ROOT = tempfile.mkdtemp(prefix='wisewallet-tests-')
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
LOGGING = {'version': 1, 'disable_existing_loggers': False, 'loggers': {
    name: {'level': 'CRITICAL'} for name in ('django.request', 'ai_assistant', 'pypdf', 'notifications')}}
