"""Comprehensive tests for M6 data dictionaries, typed settings, caching, and secret masking."""

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import StreamingHttpResponse
from django.template import Context, Template
from django.urls import reverse

from apps.accounts.tests.factories import UserFactory
from apps.sysconfig.cache import (
    dict_cache_key,
    get_dict_choices,
    get_dict_items,
    get_setting,
    setting_cache_key,
)
from apps.sysconfig.models import (
    SECRET_MASK,
    DictItem,
    DictType,
    SystemSetting,
    parse_setting_value,
)
from apps.sysconfig.services import update_dict_item, update_dict_type, update_system_setting
from apps.sysconfig.tests.factories import DictItemFactory, DictTypeFactory, SystemSettingFactory


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.django_db
def test_dict_items_caching_invalidation_and_dict_badge_tag(django_capture_on_commit_callbacks):
    admin = UserFactory(is_superuser=True)
    dt = DictTypeFactory(code="notice_level", name="公告级别")
    item = DictItemFactory(
        dict_type=dt,
        value="urgent",
        label="紧急",
        badge_style="error",
        sort_order=10,
    )

    # Uniqueness constraint per dict_type (use savepoint so PG transaction stays clean)
    with pytest.raises(IntegrityError), transaction.atomic():
        DictItemFactory(dict_type=dt, value="urgent")

    # Populates cache & renders badge
    assert get_dict_choices("notice_level") == [("urgent", "紧急")]
    assert cache.get(dict_cache_key("notice_level")) is not None

    tpl = Template("{% load sysconfig_tags %}{% dict_badge 'notice_level' 'urgent' %}")
    assert "badge-error" in tpl.render(Context())
    assert "紧急" in tpl.render(Context())

    # Updating item evicts cache on commit -> badge immediately reflects new label/style
    with django_capture_on_commit_callbacks(execute=True):
        update_dict_item(
            actor=admin,
            item=item,
            value="urgent",
            label="特急告警",
            badge_style="warning",
            sort_order=5,
            is_active=True,
        )
    assert cache.get(dict_cache_key("notice_level")) is None
    rendered = tpl.render(Context())
    assert "badge-warning" in rendered
    assert "特急告警" in rendered

    # Deactivating DictType empties get_dict_items & falls back to ghost badge
    with django_capture_on_commit_callbacks(execute=True):
        update_dict_type(actor=admin, dict_type=dt, name=dt.name, is_active=False)
    assert get_dict_items("notice_level") == []
    assert "badge-ghost" in tpl.render(Context())


def test_parse_setting_value_strict_type_coercion():
    assert parse_setting_value("str", "hello") == "hello"
    assert parse_setting_value("int", "42") == 42
    assert parse_setting_value("bool", "true") is True
    assert parse_setting_value("bool", "off") is False
    assert parse_setting_value("json", '{"a": [1, 2]}') == {"a": [1, 2]}

    for vt, bad_val in (("int", "not-an-int"), ("bool", "maybe"), ("json", "{broken")):
        with pytest.raises(ValidationError):
            parse_setting_value(vt, bad_val)


@pytest.mark.django_db
def test_system_setting_caching_type_coercion_and_invalidation(django_capture_on_commit_callbacks):
    admin = UserFactory(is_superuser=True)
    s_bool = SystemSettingFactory(key="feature.beta", value_type="bool", raw_value="false")
    SystemSettingFactory(key="site.max_items", value_type="int", raw_value="0")
    SystemSettingFactory(key="site.tags", value_type="json", raw_value='["a", "b"]')

    # False, 0, and missing keys are all returned accurately and cached
    assert get_setting("feature.beta", default=True) is False
    assert get_setting("site.max_items", default=99) == 0
    assert get_setting("site.tags") == ["a", "b"]
    assert get_setting("missing.key", default="fallback") == "fallback"
    assert cache.get(setting_cache_key("feature.beta"))["value"] is False

    # Update evicts cache on commit
    with django_capture_on_commit_callbacks(execute=True):
        update_system_setting(
            actor=admin,
            setting_obj=s_bool,
            value_type="bool",
            raw_value="true",
            is_secret=False,
        )
    assert cache.get(setting_cache_key("feature.beta")) is None
    assert get_setting("feature.beta") is True


@pytest.mark.django_db
def test_secret_setting_is_masked_in_list_edit_modal_csv_and_template_tag(
    client,
    django_capture_on_commit_callbacks,
):
    admin = UserFactory(username="cfg_admin", is_superuser=True)
    secret_val = "sk_live_ultra_secret_987654"
    secret_obj = SystemSettingFactory(
        key="sms.api_secret",
        value_type="str",
        raw_value=secret_val,
        is_secret=True,
        description="短信网关密钥",
    )
    SystemSettingFactory(key="site.title", value_type="str", raw_value="CDS 后台", is_secret=False)
    client.force_login(admin)

    # 1. List page masks secret
    list_html = client.get(reverse("sysconfig:setting_list")).content.decode()
    assert SECRET_MASK in list_html
    assert secret_val not in list_html

    # 2. Edit modal NEVER prefills plaintext secret
    modal_html = client.get(
        reverse("sysconfig:setting_edit", args=[secret_obj.pk]),
        HTTP_HX_REQUEST="true",
    ).content.decode()
    assert secret_val not in modal_html

    # 3. CSV export masks secret
    csv_resp = client.get(f"{reverse('sysconfig:setting_list')}?export=csv")
    assert isinstance(csv_resp, StreamingHttpResponse)
    csv_text = b"".join(csv_resp.streaming_content).decode("utf-8")
    assert SECRET_MASK in csv_text
    assert secret_val not in csv_text

    # 4. Template tag {% sys_setting %} refuses secret values while serving public settings
    tpl = Template(
        "{% load sysconfig_tags %}"
        "PUB={% sys_setting 'site.title' 'x' %}|"
        "SEC={% sys_setting 'sms.api_secret' 'HIDDEN' %}"
    )
    rendered = tpl.render(Context())
    assert rendered == "PUB=CDS 后台|SEC=HIDDEN"
    assert get_setting("sms.api_secret") == secret_val  # server-side Python API still works

    # 5. Editing secret with blank raw_value preserves stored secret
    with django_capture_on_commit_callbacks(execute=True):
        keep_resp = client.post(
            reverse("sysconfig:setting_edit", args=[secret_obj.pk]),
            {
                "value_type": "str",
                "raw_value": "",
                "is_secret": "on",
                "description": "更新说明但保留原密钥",
            },
            HTTP_HX_REQUEST="true",
        )
    assert keep_resp.status_code == 204
    secret_obj.refresh_from_db()
    assert secret_obj.raw_value == secret_val
    assert secret_obj.description == "更新说明但保留原密钥"


@pytest.mark.django_db
def test_sysconfig_htmx_crud_permissions_and_n_plus_one_guard(
    client,
    django_assert_max_num_queries,
    django_capture_on_commit_callbacks,
):
    normal = UserFactory(username="no_sysconfig_perm")
    client.force_login(normal)
    assert client.get(reverse("sysconfig:dict_list")).status_code == 403
    assert client.get(reverse("sysconfig:setting_list")).status_code == 403

    admin = UserFactory(username="sys_admin", is_superuser=True)
    client.force_login(admin)

    # Create dict type & item via HTMX modals
    with django_capture_on_commit_callbacks(execute=True):
        r_dt = client.post(
            reverse("sysconfig:dict_create"),
            {"code": "priority", "name": "优先级", "description": "任务优先级", "is_active": "on"},
            HTTP_HX_REQUEST="true",
        )
    assert r_dt.status_code == 204
    dt = DictType.objects.get(code="priority")

    with django_capture_on_commit_callbacks(execute=True):
        r_item = client.post(
            reverse("sysconfig:dict_item_create", args=[dt.pk]),
            {
                "value": "high",
                "label": "高",
                "badge_style": "error",
                "sort_order": "10",
                "is_active": "on",
            },
            HTTP_HX_REQUEST="true",
        )
    assert r_item.status_code == 204
    assert DictItem.objects.filter(dict_type=dt, value="high").exists()

    # Invalid int setting returns 422 in-place
    r_bad = client.post(
        reverse("sysconfig:setting_create"),
        {"key": "bad.int", "value_type": "int", "raw_value": "abc"},
        HTTP_HX_REQUEST="true",
    )
    assert r_bad.status_code == 422

    # Valid setting create + delete
    with django_capture_on_commit_callbacks(execute=True):
        r_ok = client.post(
            reverse("sysconfig:setting_create"),
            {"key": "good.int", "value_type": "int", "raw_value": "100"},
            HTTP_HX_REQUEST="true",
        )
    assert r_ok.status_code == 204
    setting_obj = SystemSetting.objects.get(key="good.int")
    assert get_setting("good.int") == 100

    # N+1 query guard across multiple dictionaries
    for _ in range(8):
        d = DictTypeFactory()
        DictItemFactory(dict_type=d)

    with django_assert_max_num_queries(5):
        resp_dicts = client.get(reverse("sysconfig:dict_list"), HTTP_HX_REQUEST="true")
    assert resp_dicts.status_code == 200

    with django_capture_on_commit_callbacks(execute=True):
        r_del = client.post(
            reverse("sysconfig:setting_delete", args=[setting_obj.pk]),
            HTTP_HX_REQUEST="true",
        )
    assert r_del.status_code == 204
    assert get_setting("good.int", default="gone") == "gone"


@pytest.mark.django_db
def test_dict_item_drag_reorder_updates_sort_order_cache_and_audit(
    client, django_capture_on_commit_callbacks
):
    from apps.audit.models import AuditLog

    dt = DictTypeFactory(code="drag_order")
    other_dt = DictTypeFactory(code="other_drag")
    i1 = DictItemFactory(dict_type=dt, value="first", label="第一", sort_order=10)
    i2 = DictItemFactory(dict_type=dt, value="second", label="第二", sort_order=20)
    i3 = DictItemFactory(dict_type=dt, value="third", label="第三", sort_order=30)
    foreign = DictItemFactory(dict_type=other_dt, value="alien", label="外部", sort_order=10)

    # Unprivileged user gets 403
    normal = UserFactory()
    client.force_login(normal)
    assert (
        client.post(
            reverse("sysconfig:dict_item_reorder", args=[dt.pk]),
            {"item_ids": [i3.pk, i1.pk, i2.pk]},
            HTTP_HX_REQUEST="true",
        ).status_code
        == 403
    )

    # Warm Redis/locmem cache before reorder
    assert [it["value"] for it in get_dict_items("drag_order")] == ["first", "second", "third"]

    admin = UserFactory(is_superuser=True)
    client.force_login(admin)
    with django_capture_on_commit_callbacks(execute=True):
        resp = client.post(
            reverse("sysconfig:dict_item_reorder", args=[dt.pk]),
            {"item_ids": [str(i3.pk), "not-an-int", str(foreign.pk), str(i1.pk), str(i2.pk)]},
            HTTP_HX_REQUEST="true",
        )
    assert resp.status_code == 204

    # Foreign item untouched; target items reordered 10, 20, 30 & cache evicted
    foreign.refresh_from_db()
    assert foreign.sort_order == 10
    assert [it["value"] for it in get_dict_items("drag_order")] == ["third", "first", "second"]

    audit = AuditLog.objects.filter(action="dict_item.reorder", target_id=str(dt.pk)).first()
    assert audit is not None
    assert audit.changes["item_order"]["new"] == ["third", "first", "second"]
