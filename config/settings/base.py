"""Base Django settings shared across all environments (12-Factor)."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, []),
    DJANGO_ADMIN_URL=(str, "admin/"),
    DJANGO_CONN_MAX_AGE=(int, 60),
)

env_file = BASE_DIR / ".env"
if env_file.exists():
    environ.Env.read_env(env_file)

# Core security
SECRET_KEY = env("DJANGO_SECRET_KEY", default="")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")
ADMIN_URL = env("DJANGO_ADMIN_URL")
# Number of trusted reverse proxies in front of Django (0=direct, 1=Nginx, 2=CDN+Nginx)
TRUSTED_PROXY_COUNT = env.int("DJANGO_TRUSTED_PROXY_COUNT", default=0)
USE_X_FORWARDED_HOST = env.bool("DJANGO_USE_X_FORWARDED_HOST", default=False)

# Configurable site branding defaults (overridable at runtime via sysconfig SystemSetting)
SITE_NAME = env("DJANGO_SITE_NAME", default="CDS Starter")
SITE_TITLE = env("DJANGO_SITE_TITLE", default="CDS 管理控制台")
SITE_SUBTITLE = env("DJANGO_SITE_SUBTITLE", default="Django 5.2 LTS · 安全认证中心")
SITE_LOGO_TEXT = env("DJANGO_SITE_LOGO_TEXT", default="D5")
SITE_LOGO_URL = env("DJANGO_SITE_LOGO_URL", default="")
SITE_FOOTER_TEXT = env("DJANGO_SITE_FOOTER_TEXT", default="Django 5.2 LTS · HAT Stack")

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "django_htmx",
]

LOCAL_APPS: list[str] = [
    "apps.core",
    "apps.accounts",
    "apps.rbac",
    "apps.sysconfig",
    "apps.audit",
    "apps.ui",
]

# Removable business modules (zero core edits required to add or delete)
BUSINESS_APPS: list[str] = [] if env.bool("DJANGO_EXCLUDE_DEMO", default=False) else ["apps.demo"]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS + BUSINESS_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.CacheControlMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.context.RequestContextMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "apps.core.htmx.HTMXErrorHandlingMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.ui.context_processors.admin_shell",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database (PostgreSQL 17 via psycopg 3)
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgres://cds:cds_dev_password@127.0.0.1:5432/cds_starter",
    ),
}
DATABASES["default"]["CONN_MAX_AGE"] = env("DJANGO_CONN_MAX_AGE")
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DATABASES["default"].setdefault("OPTIONS", {})
DATABASES["default"]["OPTIONS"].setdefault("connect_timeout", 3)

# Cache (Django 5 native RedisCache — ADR-006)
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/1")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "cds",
        "TIMEOUT": 300,
        "OPTIONS": {
            "socket_connect_timeout": 2,
            "socket_timeout": 2,
        },
    }
}

# Sessions: Redis-accelerated with PostgreSQL persistence fallback
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Custom User & Authentication (Day-1 guardrail — ADR-002 / ADR-011)
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.IdentifierModelBackend",
    "apps.accounts.backends.PhoneOTPBackend",
    "apps.rbac.backends.RBACPermissionBackend",
]
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/accounts/login/"

# Login rate-limiting & extensible Phone SMS OTP settings
LOGIN_RATE_LIMIT_MAX_ATTEMPTS = env.int("DJANGO_LOGIN_MAX_ATTEMPTS", default=5)
LOGIN_RATE_LIMIT_WINDOW_SECONDS = env.int("DJANGO_LOGIN_LOCKOUT_SECONDS", default=300)
LOGIN_SMS_ENABLED = env.bool("DJANGO_LOGIN_SMS_ENABLED", default=False)
SMS_PROVIDER_PATH = env("DJANGO_SMS_PROVIDER_PATH", default="")
LOGIN_OTP_TTL_SECONDS = env.int("DJANGO_LOGIN_OTP_TTL_SECONDS", default=300)
LOGIN_OTP_COOLDOWN_SECONDS = env.int("DJANGO_LOGIN_OTP_COOLDOWN_SECONDS", default=60)

# Security headers baseline
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Password hashing: Argon2 first (Day-1 security guardrail)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization & Timezone (Day-1 guardrail: UTC storage in PG)
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

# Static & Media files (Django 5 STORAGES abstraction — ADR-011)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Logging baseline (enriched with contextvars request_id)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_context": {
            "()": "apps.core.logging.RequestContextLogFilter",
        },
    },
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} [rid={request_id}] {name}: {message}",
            "style": "{",
        },
        "json": {
            "()": "apps.core.logging.JSONLogFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_context"],
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": env("DJANGO_LOG_LEVEL", default="INFO"),
    },
}
