"""Tests verifying Day-1 Two Scoops and Django 5.2 configuration guardrails."""

import importlib

from config.settings import base


def test_day1_timezone_i18n_and_pk_guardrails():
    assert base.USE_TZ is True
    assert base.USE_I18N is True
    assert base.TIME_ZONE == "Asia/Shanghai"
    assert base.DEFAULT_AUTO_FIELD == "django.db.models.BigAutoField"


def test_day1_storage_and_database_guardrails():
    assert "default" in base.STORAGES
    assert "staticfiles" in base.STORAGES
    assert base.DATABASES["default"]["CONN_HEALTH_CHECKS"] is True
    assert base.DATABASES["default"]["OPTIONS"]["connect_timeout"] == 3


def test_day1_redis_and_argon2_guardrails():
    assert base.PASSWORD_HASHERS[0] == "django.contrib.auth.hashers.Argon2PasswordHasher"
    default_cache = base.CACHES["default"]
    assert default_cache["BACKEND"] == "django.core.cache.backends.redis.RedisCache"
    assert default_cache["KEY_PREFIX"] == "cds"
    assert default_cache["OPTIONS"]["socket_timeout"] == 2
    assert default_cache["OPTIONS"]["socket_connect_timeout"] == 2


def test_wsgi_and_asgi_default_to_production_settings():
    for module_name in ("config.wsgi", "config.asgi"):
        source = importlib.util.find_spec(module_name)
        assert source is not None and source.origin is not None
        with open(source.origin, encoding="utf-8") as fh:
            assert "config.settings.production" in fh.read()
