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
        "vendor/sweetalert2.min.js",
        "vendor/sweetalert2.min.css",
        "vendor/flatpickr.min.js",
        "vendor/flatpickr.min.css",
        "vendor/flatpickr-zh.js",
        "vendor/sortable.min.js",
        "vendor/tom-select.complete.min.js",
        "vendor/tom-select.min.css",
    ):
        asset = static_dir / rel
        assert asset.exists(), f"Missing static asset: {asset}"
        assert asset.stat().st_size > 500, f"Static asset unexpectedly empty: {asset}"


@pytest.mark.django_db
def test_on_demand_js_libraries_and_global_ux_widgets(client):
    from apps.sysconfig.tests.factories import DictTypeFactory

    admin = UserFactory(is_superuser=True)
    client.force_login(admin)

    # 1. Home page loads global SweetAlert2, progress bar & Cmd+K palette, NOT page-specific libs
    home_html = client.get(reverse("ui:home")).content.decode()
    assert "htmx-progress-bar" in home_html
    assert "cds-command-items" in home_html
    assert "static/vendor/sweetalert2.min.js" in home_html
    assert "static/vendor/flatpickr.min.js" not in home_html
    assert "static/vendor/sortable.min.js" not in home_html
    assert "static/vendor/tom-select.complete.min.js" not in home_html

    # 2. Audit log page loads Flatpickr on-demand
    audit_html = client.get(reverse("audit:log_list")).content.decode()
    assert "static/vendor/flatpickr.min.js" in audit_html
    assert "static/vendor/flatpickr-zh.js" in audit_html
    assert "data-datepicker" in audit_html

    # 3. Dict item page loads SortableJS on-demand
    dt = DictTypeFactory()
    dict_html = client.get(reverse("sysconfig:dict_item_list", args=[dt.pk])).content.decode()
    assert "static/vendor/sortable.min.js" in dict_html
    assert "data-sortable-url" in dict_html

    # 4. RBAC user list loads Tom Select on-demand
    users_html = client.get(reverse("rbac:user_list")).content.decode()
    assert "static/vendor/tom-select.complete.min.js" in users_html
    assert 'data-tom-select="single"' in users_html


@pytest.mark.django_db
def test_dev_asset_version_cache_buster_active_only_in_debug(client, settings):
    user = UserFactory(is_superuser=True)
    client.force_login(user)

    settings.DEBUG = True
    dev_html = client.get(reverse("ui:home")).content.decode()
    assert "static/css/app.css?v=" in dev_html
    assert "static/js/app.js?v=" in dev_html

    settings.DEBUG = False
    prod_html = client.get(reverse("ui:home")).content.decode()
    assert "static/css/app.css?v=" not in prod_html
    assert "static/js/app.js?v=" not in prod_html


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
