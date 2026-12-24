"""Tests for M5 reusable DaisyUI + HTMX UI component template tags."""

from django import forms
from django.core.paginator import Paginator
from django.template import Context, Template
from django.test import RequestFactory


def test_querystring_sort_and_export_tags_preserve_active_filters():
    rf = RequestFactory()
    request = rf.get("/rbac/users/?q=alice&status=active&page=3")

    tpl = Template(
        "{% load ui_components %}"
        "SORT1={{ '' }}{% sort_url request 'username' '' %}|"
        "SORT2={% sort_url request 'username' 'username' %}|"
        "IND={% sort_indicator '-username' 'username' %}|"
        "EXP={% export_csv_url request %}"
    )
    rendered = tpl.render(Context({"request": request}))
    assert "q=alice" in rendered
    assert "status=active" in rendered
    assert "sort=username" in rendered
    assert "sort=-username" in rendered
    assert "page=3" not in rendered
    assert "IND=↓" in rendered
    assert "export=csv" in rendered


def test_ui_field_badge_stat_empty_and_pagination_components():
    class DemoForm(forms.Form):
        name = forms.CharField(label="名称", required=True)
        enabled = forms.BooleanField(label="启用", required=False)

    bound_form = DemoForm(data={"name": ""})
    assert not bound_form.is_valid()

    rf = RequestFactory()
    request = rf.get("/items/?q=hello")
    page_obj = Paginator(list(range(30)), 10).get_page(2)

    tpl = Template(
        "{% load ui_components %}"
        "{% ui_field form.name %}"
        "{% ui_field form.enabled %}"
        "{% ui_badge '运行中' 'success' %}"
        "{% ui_stat '总用户数' 42 '近7日新增' 'primary' %}"
        "{% ui_empty '暂无记录' '请新增' 4 %}"
        "{% ui_pagination page_obj 'demo-table' %}"
    )
    html = tpl.render(Context({"form": bound_form, "page_obj": page_obj, "request": request}))

    assert "名称" in html
    assert "text-error" in html
    assert "badge-success" in html
    assert "总用户数" in html
    assert "42" in html
    assert 'colspan="4"' in html
    assert 'hx-target="#demo-table"' in html
    assert "page=1" in html and "page=3" in html
    assert "q=hello" in html
