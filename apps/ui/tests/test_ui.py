"""Integration tests for the M2/M3 DaisyUI + HTMX + Alpine admin shell."""

import json
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from apps.accounts.tests.factories import UserFactory


@pytest.mark.django_db
def test_home_requires_authentication(client):
    resp = client.get(reverse("ui:home"))
    assert resp.status_code == 302
    assert resp["Location"].startswith(reverse("accounts:login"))


@pytest.mark.django_db
def test_home_renders_admin_shell_with_autodiscovered_menu_and_csrf(client):
    user = UserFactory(username="shelluser", display_name="测试管理员")
    client.force_login(user)

    response = client.get(reverse("ui:home"))
    html = response.content.decode()

    assert response.status_code == 200
    assert "X-Request-ID" in response
    assert "CDS Starter" in html
    assert "系统概览" in html
    assert "测试管理员" in html
    assert "X-CSRFToken" in html
    assert "static/css/app.css" in html
    assert "static/vendor/htmx.min.js" in html
    assert "static/vendor/alpine.min.js" in html


@pytest.mark.django_db
def test_home_htmx_request_returns_partial_without_layout_shell(client):
    client.force_login(UserFactory())
    response = client.get(reverse("ui:home"), HTTP_HX_REQUEST="true")
    html = response.content.decode()

    assert response.status_code == 200
    assert "<!doctype html>" not in html.lower()
    assert "测试 HX-Trigger Toast" in html


@pytest.mark.django_db
def test_preview_toast_and_modal_htmx_protocol(client):
    client.force_login(UserFactory())

    toast_resp = client.post(
        reverse("ui:preview_toast"),
        {"level": "success"},
        HTTP_HX_REQUEST="true",
    )
    assert toast_resp.status_code == 204
    trigger = json.loads(toast_resp["HX-Trigger"])
    assert trigger["showToast"]["level"] == "success"

    modal_get = client.get(reverse("ui:preview_modal"), HTTP_HX_REQUEST="true")
    assert modal_get.status_code == 200
    assert "HTMX 全局弹窗协议演示" in modal_get.content.decode()

    modal_post = client.post(reverse("ui:preview_modal"), HTTP_HX_REQUEST="true")
    assert modal_post.status_code == 204
    modal_trigger = json.loads(modal_post["HX-Trigger"])
    assert modal_trigger["closeModal"] is True
    assert modal_trigger["showToast"]["level"] == "success"


def test_404_handler_renders_daisyui_page_for_browser_and_toast_for_htmx(client):
    full_resp = client.get("/this-route-does-not-exist/")
    assert full_resp.status_code == 404
    assert "请求的页面不存在" in full_resp.content.decode()

    htmx_resp = client.get("/this-route-does-not-exist/", HTTP_HX_REQUEST="true")
    assert htmx_resp.status_code == 404
    assert htmx_resp["HX-Reswap"] == "none"
    assert json.loads(htmx_resp["HX-Trigger"])["showToast"]["level"] == "warning"


def test_vendored_static_assets_exist_for_offline_deployment():
    static_dir = Path(settings.BASE_DIR) / "static"
    for rel in (
        "css/app.css",
        "js/app.js",
        "vendor/htmx.min.js",
        "vendor/alpine.min.js",
    ):
        asset = static_dir / rel
        assert asset.exists(), f"Missing static asset: {asset}"
        assert asset.stat().st_size > 500, f"Static asset unexpectedly empty: {asset}"


@pytest.mark.django_db
def test_site_branding_env_defaults_and_runtime_sysconfig_override(
    client, settings, django_capture_on_commit_callbacks
):
    from django.core.cache import cache

    from apps.sysconfig.services import create_system_setting

    cache.clear()
    settings.SITE_NAME = "星云中台"
    settings.SITE_LOGO_TEXT = "XY"
    settings.SITE_LOGO_URL = ""

    user = UserFactory(is_superuser=True)
    client.force_login(user)

    resp1 = client.get(reverse("ui:home"))
    html1 = resp1.content.decode()
    assert "星云中台" in html1
    assert "XY" in html1

    # Runtime override via SystemSetting (zero restart)
    with django_capture_on_commit_callbacks(execute=True):
        create_system_setting(
            actor=user,
            key="site_name",
            value_type="str",
            raw_value="银河运营平台",
        )
        create_system_setting(
            actor=user,
            key="site_logo_url",
            value_type="str",
            raw_value="/static/img/custom-logo.svg",
        )

    resp2 = client.get(reverse("ui:home"))
    html2 = resp2.content.decode()
    assert "银河运营平台" in html2
    assert 'src="/static/img/custom-logo.svg"' in html2


@pytest.mark.django_db
def test_site_logo_url_blocks_javascript_xss_scheme(client, settings):
    from django.core.cache import cache

    cache.clear()
    settings.SITE_LOGO_URL = "javascript:alert(1)"
    settings.SITE_LOGO_TEXT = "SAFE"

    resp = client.get(reverse("accounts:login"))
    html = resp.content.decode()
    assert "javascript:alert" not in html
    assert "SAFE" in html
