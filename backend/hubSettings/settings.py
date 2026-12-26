"""
Django settings for WiseWallet.

Everything that differs between environments comes from environment variables
(or a .env file at the repository root); see .env.example there.
"""
from datetime import timedelta
from pathlib import Path

import dj_database_url
from corsheaders.defaults import default_headers
from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY')
# Off unless asked for: forgetting to set it must not expose tracebacks.
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1', cast=Csv())

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
    'drf_spectacular_sidecar',

    'core',
    'hubModels',
    'hubAPI',
    'accounts',
    'transactions',
    'recurring',
    'budgets',
    'savings',
    'analytics',
    'reports',
    'receipts',
    'ai_assistant',
    'notifications',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'hubSettings.urls'
WSGI_APPLICATION = 'hubSettings.wsgi.application'
AUTH_USER_MODEL = 'hubModels.HubUser'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# --- Data stores -----------------------------------------------------------

DATABASES = {
    'default': dj_database_url.parse(
        config('DATABASE_URL', default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
        conn_max_age=60,
        conn_health_checks=True,
    ),
}

# The cache only backs rate limiting. Without Redis each worker process counts
# separately, so set REDIS_URL when running more than one.
REDIS_URL = config('REDIS_URL', default='')
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
    } if REDIS_URL else {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    },
}

# --- API -------------------------------------------------------------------

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    # Endpoints that must be public say so explicitly.
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',),
    'DEFAULT_RENDERER_CLASSES': ('core.api.ExactJSONRenderer',),
    'DEFAULT_PAGINATION_CLASS': 'core.api.StandardPagination',
    'DEFAULT_FILTER_BACKENDS': ('django_filters.rest_framework.DjangoFilterBackend',),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'EXCEPTION_HANDLER': 'core.api.exception_handler',
    'DEFAULT_THROTTLE_CLASSES': ('rest_framework.throttling.ScopedRateThrottle',),
    'DEFAULT_THROTTLE_RATES': {
        'login': '10/min',
        'login_account': '30/hour',
        'register': '20/hour',
        'refresh': '60/min',
        'password': '10/hour',
        'assistant': '20/min',
        'ocr': '20/min',
        'import': '30/min',
    },
    # Proxies in front of Django, so rate limits see the client and not nginx.
    'NUM_PROXIES': config('NUM_PROXIES', default=0, cast=int),
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'WiseWallet API',
    'DESCRIPTION': 'Personal finance API. Monetary values are decimal strings.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SERVE_PERMISSIONS': ['rest_framework.permissions.AllowAny'],
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'SCHEMA_PATH_PREFIX': r'/api/v1',
    'ENUM_NAME_OVERRIDES': {
        'TransactionTypeEnum': 'hubModels.models.Transaction.TRANSACTION_TYPES',
        'EntryTypeEnum': 'hubModels.models.CustomLabel.KINDS',
    },
}

COOKIE_SECURE = config('COOKIE_SECURE', default=not DEBUG, cast=bool)

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=5),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=15),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    # Tokens embed a hash of the password, so changing it ends every session.
    'CHECK_REVOKE_TOKEN': True,
    'AUTH_HEADER_TYPES': ('Bearer',),

    # Read by accounts.session
    'AUTH_COOKIE': 'refresh_token',
    'AUTH_COOKIE_SECURE': COOKIE_SECURE,
    'AUTH_COOKIE_HTTP_ONLY': True,
    'AUTH_COOKIE_PATH': '/api/',
    # Lax means other sites cannot make the browser send it on a POST. Only
    # change it (to None) if the frontend is served from an unrelated domain.
    'AUTH_COOKIE_SAMESITE': config('COOKIE_SAMESITE', default='Lax'),
}

# --- Browser security ------------------------------------------------------

# Only needed when the frontend is on another origin. In development Vite
# proxies /api, and in production nginx does.
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='', cast=Csv())
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = default_headers
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())

SESSION_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SECURE = COOKIE_SECURE
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

if config('BEHIND_TLS_PROXY', default=False, cast=bool):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r'^api/health/$']
    SECURE_HSTS_SECONDS = config('HSTS_SECONDS', default=3600, cast=int)

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': f'django.contrib.auth.password_validation.{name}'} for name in (
        'UserAttributeSimilarityValidator',
        'MinimumLengthValidator',
        'CommonPasswordValidator',
        'NumericPasswordValidator',
    )
]

# --- Localisation ----------------------------------------------------------

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'  # Storage. Each user has their own display timezone.
USE_I18N = True
USE_TZ = True

# --- Files -----------------------------------------------------------------

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Private: never mapped to a URL. Receipts are streamed by an authenticated view.
MEDIA_ROOT = config('MEDIA_ROOT', default=str(BASE_DIR / 'media'))
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES

# --- Email -----------------------------------------------------------------

EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='localhost')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='WiseWallet <noreply@localhost>')

# --- AI assistant (optional) -------------------------------------------------

# Dotted path to an ai_assistant.providers.LLMProvider subclass.
AI_PROVIDER = config('AI_PROVIDER', default='ai_assistant.providers.AnthropicProvider')
AI_API_KEY = config('AI_API_KEY', default='')
AI_MODEL = config('AI_MODEL', default='claude-opus-5-6')
AI_EFFORT = config('AI_EFFORT', default='low')

# --- Logging -----------------------------------------------------------------

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'line': {'format': '{asctime} {levelname} {name} {message}', 'style': '{'},
    },
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'line'}},
    'root': {'handlers': ['console'], 'level': config('LOG_LEVEL', default='INFO')},
    # Debug level on these would print request bodies: financial data.
    'loggers': {name: {'level': 'WARNING'} for name in ('anthropic', 'httpx2', 'PIL')},
}
