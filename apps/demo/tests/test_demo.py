"""End-to-end tests for apps.demo proving full zero-invasion platform integration."""

import pytest
from django.http import StreamingHttpResponse
from django.urls import reverse

from apps.accounts.tests.factories import UserFactory
from apps.audit.models import AuditLog
from apps.demo.models import Announcement
from apps.demo.services import create_announcement
from apps.sysconfig.tests.factories import DictItemFactory, DictTypeFactory


@pytest.mark.django_db
def test_demo_announcement_crud_dict_badge_audit_export_and_dashboard(
    client,
    django_assert_max_num_queries,
):
    # Unpermitted user gets 403 and does not see demo menu/widget
    normal = UserFactory(username="plain_demo_user")
    client.force_login(normal)
    assert client.get(reverse("demo:announcement_list")).status_code == 403
    assert "系统公告" not in client.get(reverse("ui:home")).content.decode()

    # Seed sysconfig dictionary for announcement_level
    dt = DictTypeFactory(code="announcement_level", name="公告级别")
    DictItemFactory(dict_type=dt, value="error", label="特急停机", badge_style="error")

    admin = UserFactory(username="demo_admin", is_superuser=True)
    client.force_login(admin)

    # 1. Create via HTMX modal
    create_resp = client.post(
        reverse("demo:announcement_create"),
        {
            "title": "系统维护通知",
            "level": "error",
            "content": "今晚 23:00 例行升级",
            "is_pinned": "on",
            "is_published": "on",
        },
        HTTP_HX_REQUEST="true",
    )
    assert create_resp.status_code == 204
    ann = Announcement.objects.get(title="系统维护通知")
    assert AuditLog.objects.filter(
        action="demo.announcement.create", target_id=str(ann.pk)
    ).exists()

    # 2. List renders dict_badge ("特急停机") & Dashboard shows demo widget
    list_html = client.get(reverse("demo:announcement_list")).content.decode()
    assert "系统维护通知" in list_html
    assert "特急停机" in list_html
    assert "badge-error" in list_html

    dash_html = client.get(reverse("ui:home")).content.decode()
    assert "系统公告动态" in dash_html
    assert "系统维护通知" in dash_html

    # 3. Edit + Toggle publish + CSV export
    edit_resp = client.post(
        reverse("demo:announcement_edit", args=[ann.pk]),
        {
            "title": "系统维护通知(改期)",
            "level": "error",
            "content": "改至周六升级",
            "is_pinned": "on",
            "is_published": "on",
        },
        HTTP_HX_REQUEST="true",
    )
    assert edit_resp.status_code == 204
    assert AuditLog.objects.filter(
        action="demo.announcement.update", target_id=str(ann.pk)
    ).exists()

    csv_resp = client.get(f"{reverse('demo:announcement_list')}?export=csv")
    assert isinstance(csv_resp, StreamingHttpResponse)
    csv_text = b"".join(csv_resp.streaming_content).decode("utf-8")
    assert "系统维护通知(改期)" in csv_text

    # 4. N+1 query guard across multiple announcements
    for i in range(8):
        create_announcement(actor=admin, title=f"批量公告-{i}", level="error")
    with django_assert_max_num_queries(6):
        resp_partial = client.get(reverse("demo:announcement_list"), HTTP_HX_REQUEST="true")
    assert resp_partial.status_code == 200

    # 5. Soft delete hides record from default manager while preserving in all_objects + audit
    del_resp = client.post(
        reverse("demo:announcement_delete", args=[ann.pk]), HTTP_HX_REQUEST="true"
    )
    assert del_resp.status_code == 204
    assert not Announcement.objects.filter(pk=ann.pk).exists()
    assert Announcement.all_objects.filter(pk=ann.pk).exists()
    assert AuditLog.objects.filter(
        action="demo.announcement.delete", target_id=str(ann.pk)
    ).exists()
