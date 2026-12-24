"""Tests for /healthz and /readyz probe endpoints."""

from unittest.mock import patch

import pytest
from django.urls import reverse


def test_healthz_returns_ok_and_disallows_post(client):
    url = reverse("healthz")
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "no-store" in response["Cache-Control"]

    post_resp = client.post(url)
    assert post_resp.status_code == 405


@pytest.mark.django_db
def test_readyz_returns_200_when_db_and_cache_are_healthy(client):
    response = client.get(reverse("readyz"))

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "cache": "ok"},
    }


@pytest.mark.django_db
def test_readyz_returns_503_on_database_error_without_leaking_secret(client):
    with patch("config.health.connections") as mock_connections:
        mock_connections.__getitem__.return_value.cursor.side_effect = RuntimeError(
            "postgres://cds:super_secret@db/cds"
        )
        response = client.get(reverse("readyz"))

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {"database": "error", "cache": "ok"},
    }
    assert "super_secret" not in response.content.decode()


@pytest.mark.django_db
def test_readyz_returns_503_on_cache_connection_error(client):
    with patch("config.health.caches") as mock_caches:
        mock_caches.__getitem__.return_value.set.side_effect = ConnectionError("redis_secret_token")
        response = client.get(reverse("readyz"))

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {"database": "ok", "cache": "error"},
    }
    assert "redis_secret_token" not in response.content.decode()


@pytest.mark.django_db
def test_readyz_returns_503_on_cache_readback_mismatch(client):
    with patch("config.health.caches") as mock_caches:
        mock_cache = mock_caches.__getitem__.return_value
        mock_cache.get.return_value = None
        response = client.get(reverse("readyz"))

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {"database": "ok", "cache": "error"},
    }
