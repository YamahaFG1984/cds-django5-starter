"""Tests for M9 production hardening: JSON logging, deploy checks, Dockerfile, and CI."""

import json
import logging
import os
import secrets
import subprocess
import sys
from pathlib import Path

from apps.core.context import RequestContextData, reset_request_context, set_request_context
from apps.core.logging import JSONLogFormatter, RequestContextLogFilter

BASE_DIR = Path(__file__).resolve().parent.parent


def test_structured_json_logging_enriches_request_id_and_formats_exceptions():
    log_filter = RequestContextLogFilter()
    formatter = JSONLogFormatter()

    token = set_request_context(
        RequestContextData(
            request_id="rid-prod-999",
            client_ip="198.51.100.42",
            user_agent="ProdCheck/1.0",
        )
    )
    try:
        try:
            raise RuntimeError("synthetic failure")
        except RuntimeError:
            record = logging.LogRecord(
                name="apps.demo",
                level=logging.ERROR,
                pathname=__file__,
                lineno=1,
                msg="Operation failed for %s",
                args=("order#1",),
                exc_info=sys.exc_info(),
            )
            assert log_filter.filter(record) is True
            line = formatter.format(record)
    finally:
        reset_request_context(token)

    assert "\n" not in line
    payload = json.loads(line)
    assert payload["level"] == "ERROR"
    assert payload["logger"] == "apps.demo"
    assert payload["request_id"] == "rid-prod-999"
    assert payload["client_ip"] == "198.51.100.42"
    assert payload["message"] == "Operation failed for order#1"
    assert "RuntimeError: synthetic failure" in payload["exception"]


def test_production_settings_fail_fast_and_pass_deploy_check():
    # 1. Missing/insecure SECRET_KEY fails fast
    bad_env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": "django-insecure-weak",
        "DJANGO_ALLOWED_HOSTS": "admin.example.com",
    }
    bad_res = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=str(BASE_DIR),
        env=bad_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_res.returncode != 0
    assert "ImproperlyConfigured" in bad_res.stderr

    # 2. Strong secret + explicit host passes `manage.py check --deploy` with 0 issues
    good_env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
        "DJANGO_ALLOWED_HOSTS": "admin.example.com",
    }
    good_res = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy"],
        cwd=str(BASE_DIR),
        env=good_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert good_res.returncode == 0, f"check --deploy failed:\n{good_res.stdout}\n{good_res.stderr}"
    assert "no issues" in good_res.stdout


def test_dockerfile_and_ci_security_invariants():
    dockerfile = (BASE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "AS frontend-builder" in dockerfile
    assert "AS python-builder" in dockerfile
    assert "AS runtime" in dockerfile
    assert "USER appuser" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "collectstatic --noinput" in dockerfile
    assert "gunicorn" in dockerfile

    # Final runtime stage must not install or run Node/npm
    runtime_stage = dockerfile.split("AS runtime", maxsplit=1)[1]
    assert "npm" not in runtime_stage
    assert "node:" not in runtime_stage

    ci_file = BASE_DIR / ".github/workflows/ci.yml"
    assert ci_file.exists()
    ci_text = ci_file.read_text(encoding="utf-8")
    assert "postgres:17-alpine" in ci_text
    assert "redis:7-alpine" in ci_text
    assert "manage.py check --deploy" in ci_text
    assert "scripts/check_docs.py" in ci_text
