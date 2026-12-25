"""Management command generating a zero-invasion, Ruff-clean business module skeleton."""

import keyword
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

_MODULE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
_RESERVED_NAMES = frozenset({"core", "ui", "accounts", "rbac", "sysconfig", "audit", "config"})


def _to_pascal(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_") if part)


def _render_files(name: str, title: str) -> dict[str, str]:
    pascal = _to_pascal(name)
    model = f"{pascal}Item"
    model_lower = model.lower()

    list_tpl = (
        '{% extends "layouts/admin.html" %}\n\n'
        f"{{% block title %}}{title} · {{{{ site_brand.name }}}}{{% endblock %}}\n"
        f"{{% block breadcrumbs %}}<li>业务模块</li><li>{title}</li>{{% endblock %}}\n\n"
        "{% block content %}\n"
        '<div class="space-y-4">\n'
        '  <div class="flex items-center justify-between">\n'
        f'    <h1 class="text-2xl font-bold">{title}</h1>\n'
        f"    {{% if perms.{name}.add_{model_lower} %}}\n"
        '      <button type="button" class="btn btn-primary btn-sm"\n'
        f"        hx-get=\"{{% url '{name}:item_create' %}}\"\n"
        '        hx-target="#global-modal-body" hx-swap="innerHTML">+ 新增</button>\n'
        "    {% endif %}\n"
        "  </div>\n"
        f'  <div id="{name}-table-container"\n'
        f"    hx-get=\"{{% url '{name}:item_list' %}}\"\n"
        '    hx-trigger="refreshTable from:body" hx-swap="innerHTML">\n'
        f'    {{% include "{name}/partials/item_table.html" %}}\n'
        "  </div>\n"
        "</div>\n"
        "{% endblock %}\n"
    )

    table_tpl = (
        "{% load ui_components %}\n"
        '<div class="bg-base-100 rounded-xl border border-base-300/80 shadow-xs overflow-hidden">\n'
        '  <div class="overflow-x-auto">\n'
        '    <table class="table">\n'
        "      <thead>\n"
        '        <tr><th>名称</th><th>状态</th><th class="text-right">操作</th></tr>\n'
        "      </thead>\n"
        "      <tbody>\n"
        "        {% for item in items %}\n"
        '          <tr class="hover:bg-base-200/50 transition-colors">\n'
        '            <td class="font-medium">{{ item.name }}</td>\n'
        "            <td>\n"
        '              {% if item.is_active %}{% ui_badge "启用" "success" %}\n'
        '              {% else %}{% ui_badge "停用" "ghost" %}{% endif %}\n'
        "            </td>\n"
        '            <td class="text-right">\n'
        '              <button type="button"\n'
        '                class="btn btn-ghost btn-sm font-normal text-primary"\n'
        f"                hx-get=\"{{% url '{name}:item_edit' item.pk %}}\"\n"
        '                hx-target="#global-modal-body" hx-swap="innerHTML">编辑</button>\n'
        "            </td>\n"
        "          </tr>\n"
        "        {% empty %}\n"
        '          {% ui_empty "暂无数据" "" 3 %}\n'
        "        {% endfor %}\n"
        "      </tbody>\n"
        "    </table>\n"
        "  </div>\n"
        f'  {{% ui_pagination page_obj "{name}-table-container" %}}\n'
        "</div>\n"
    )

    modal_tpl = (
        "{% load ui_components %}\n"
        '<div class="space-y-4">\n'
        '  <h3 class="text-lg font-bold">\n'
        f'    {{% if mode == "create" %}}新增{title}{{% else %}}编辑{title}{{% endif %}}\n'
        "  </h3>\n"
        '  <form method="post"\n'
        f"    hx-post=\"{{% if mode == 'create' %}}{{% url '{name}:item_create' %}}"
        f"{{% else %}}{{% url '{name}:item_edit' item.pk %}}{{% endif %}}\"\n"
        '    hx-target="#global-modal-body" hx-swap="innerHTML" class="space-y-3">\n'
        "    {% csrf_token %}\n"
        "    {% ui_field form.name %}\n"
        "    {% ui_field form.description %}\n"
        "    {% ui_field form.is_active %}\n"
        '    <div class="modal-action pt-2">\n'
        '      <button type="button" class="btn btn-ghost btn-sm"\n'
        "        onclick=\"document.getElementById('global-modal').close()\">取消</button>\n"
        '      <button type="submit" class="btn btn-primary btn-sm">保存</button>\n'
        "    </div>\n"
        "  </form>\n"
        "</div>\n"
    )

    return {
        "__init__.py": f'"""Business domain module: {title} (zero-invasion plugin)."""\n',
        "apps.py": (
            f'"""AppConfig for apps.{name}."""\n\n'
            "from django.apps import AppConfig\n\n\n"
            f"class {pascal}Config(AppConfig):\n"
            '    default_auto_field = "django.db.models.BigAutoField"\n'
            f'    name = "apps.{name}"\n'
            f'    verbose_name = "{title}"\n'
        ),
        "models.py": (
            f'"""Domain models for apps.{name}."""\n\n'
            "from django.db import models\n"
            "from django.utils.translation import gettext_lazy as _\n\n"
            "from apps.core.models import PublicIDModel, TimeStampedModel\n\n\n"
            f"class {model}(TimeStampedModel, PublicIDModel):\n"
            f'    """Primary entity for {title}."""\n\n'
            '    name = models.CharField(_("名称"), max_length=120)\n'
            '    description = models.TextField(_("说明"), blank=True, default="")\n'
            '    is_active = models.BooleanField(_("启用"), default=True, db_index=True)\n\n'
            "    class Meta:\n"
            f'        verbose_name = _("{title}")\n'
            f'        verbose_name_plural = _("{title}")\n'
            '        ordering = ["-created_at"]\n\n'
            "    def __str__(self) -> str:\n"
            "        return self.name\n"
        ),
        "selectors.py": (
            f'"""Read selectors for apps.{name}."""\n\n'
            "from django.db.models import Q, QuerySet\n\n"
            f"from apps.{name}.models import {model}\n\n\n"
            f'def list_items(*, query: str = "") -> QuerySet[{model}]:\n'
            f'    """Return filtered {model} queryset."""\n'
            f'    qs = {model}.objects.all().order_by("-created_at", "-id")\n'
            "    clean_q = query.strip()\n"
            "    if clean_q:\n"
            "        qs = qs.filter("
            "Q(name__icontains=clean_q) | Q(description__icontains=clean_q))\n"
            "    return qs\n"
        ),
        "services.py": (
            f'"""Pure write services for apps.{name} (zero HttpRequest — ADR-007)."""\n\n'
            "from django.db import transaction\n\n"
            "from apps.accounts.models import User\n"
            "from apps.audit.services import build_changes_diff, record_audit\n"
            f"from apps.{name}.models import {model}\n\n\n"
            "@transaction.atomic\n"
            "def create_item(\n"
            "    *,\n"
            "    actor: User,\n"
            "    name: str,\n"
            '    description: str = "",\n'
            "    is_active: bool = True,\n"
            f") -> {model}:\n"
            f"    obj = {model}(\n"
            "        name=name.strip(),\n"
            "        description=description.strip(),\n"
            "        is_active=is_active,\n"
            "    )\n"
            "    obj.full_clean()\n"
            "    obj.save()\n"
            "    record_audit(\n"
            "        actor=actor,\n"
            f'        action="{name}.item.create",\n'
            "        target=obj,\n"
            "        changes=build_changes_diff(\n"
            "            {},\n"
            '            {"name": obj.name, "is_active": obj.is_active},\n'
            "        ),\n"
            "    )\n"
            "    return obj\n\n\n"
            "@transaction.atomic\n"
            "def update_item(\n"
            "    *,\n"
            "    actor: User,\n"
            f"    item: {model},\n"
            "    name: str,\n"
            '    description: str = "",\n'
            "    is_active: bool = True,\n"
            f") -> {model}:\n"
            '    before = {"name": item.name, "is_active": item.is_active}\n'
            "    item.name = name.strip()\n"
            "    item.description = description.strip()\n"
            "    item.is_active = is_active\n"
            "    item.full_clean()\n"
            "    item.save()\n"
            '    after = {"name": item.name, "is_active": item.is_active}\n'
            "    record_audit(\n"
            "        actor=actor,\n"
            f'        action="{name}.item.update",\n'
            "        target=item,\n"
            "        changes=build_changes_diff(before, after),\n"
            "    )\n"
            "    return item\n"
        ),
        "forms.py": (
            f'"""Forms for apps.{name}."""\n\n'
            "from django import forms\n"
            "from django.utils.translation import gettext_lazy as _\n\n\n"
            f"class {model}Form(forms.Form):\n"
            "    name = forms.CharField(\n"
            '        label=_("名称"),\n'
            "        max_length=120,\n"
            '        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),\n'
            "    )\n"
            "    description = forms.CharField(\n"
            '        label=_("说明"),\n'
            "        required=False,\n"
            "        widget=forms.Textarea("
            'attrs={"class": "textarea textarea-bordered w-full", "rows": 3}),\n'
            "    )\n"
            "    is_active = forms.BooleanField(\n"
            '        label=_("启用状态"),\n'
            "        required=False,\n"
            "        initial=True,\n"
            "        widget=forms.CheckboxInput("
            'attrs={"class": "checkbox checkbox-sm checkbox-primary"}),\n'
            "    )\n"
        ),
        "views.py": (
            f'"""HTMX CRUD views for apps.{name}."""\n\n'
            "from django.shortcuts import get_object_or_404\n"
            "from django.utils.translation import gettext as _\n"
            "from django.views import View\n"
            "from django.views.generic import TemplateView\n\n"
            "from apps.core.views import (\n"
            "    BaseListViewMixin,\n"
            "    HTMXModalFormMixin,\n"
            "    PermissionAccessMixin,\n"
            ")\n"
            f"from apps.{name}.forms import {model}Form\n"
            f"from apps.{name}.models import {model}\n"
            f"from apps.{name}.selectors import list_items\n"
            f"from apps.{name}.services import create_item, update_item\n\n\n"
            f"class {model}ListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):\n"
            f'    permission_required = "{name}.view_{model_lower}"\n'
            f'    template_name = "{name}/item_list.html"\n'
            f'    partial_template_name = "{name}/partials/item_table.html"\n'
            '    context_object_list_name = "items"\n'
            '    allowed_sort_fields = ("name", "created_at")\n'
            '    default_sort = "-created_at"\n'
            f'    export_filename = "{name}.csv"\n'
            "    export_fields = (\n"
            '        ("名称", "name"),\n'
            '        ("启用", "is_active"),\n'
            '        ("创建时间", "created_at"),\n'
            "    )\n\n"
            "    def get_base_queryset(self):\n"
            '        return list_items(query=self.request.GET.get("q", "").strip())\n\n'
            "    def get_context_data(self, **kwargs):\n"
            "        context = super().get_context_data(**kwargs)\n"
            '        context["q"] = self.request.GET.get("q", "").strip()\n'
            "        return context\n\n\n"
            f"class {model}CreateView(PermissionAccessMixin, HTMXModalFormMixin, View):\n"
            f'    permission_required = "{name}.add_{model_lower}"\n'
            f'    template_name = "{name}/partials/item_form_modal.html"\n'
            f"    form_class = {model}Form\n"
            '    success_message = _("已创建")\n\n'
            "    def get_extra_context(self):\n"
            '        return {"mode": "create"}\n\n'
            "    def perform_save(self, form):\n"
            "        create_item(\n"
            "            actor=self.request.user,\n"
            '            name=form.cleaned_data["name"],\n'
            '            description=form.cleaned_data["description"],\n'
            '            is_active=bool(form.cleaned_data["is_active"]),\n'
            "        )\n\n\n"
            f"class {model}EditView(PermissionAccessMixin, HTMXModalFormMixin, View):\n"
            f'    permission_required = "{name}.change_{model_lower}"\n'
            f'    template_name = "{name}/partials/item_form_modal.html"\n'
            f"    form_class = {model}Form\n"
            '    success_message = _("已更新")\n\n'
            f"    def _get_obj(self) -> {model}:\n"
            '        if not hasattr(self, "_obj"):\n'
            f'            self._obj = get_object_or_404({model}, pk=self.kwargs["pk"])\n'
            "        return self._obj\n\n"
            "    def get_form_kwargs(self):\n"
            "        obj = self._get_obj()\n"
            "        return {\n"
            '            "initial": {\n'
            '                "name": obj.name,\n'
            '                "description": obj.description,\n'
            '                "is_active": obj.is_active,\n'
            "            }\n"
            "        }\n\n"
            "    def get_extra_context(self):\n"
            '        return {"mode": "edit", "item": self._get_obj()}\n\n'
            "    def perform_save(self, form):\n"
            "        update_item(\n"
            "            actor=self.request.user,\n"
            "            item=self._get_obj(),\n"
            '            name=form.cleaned_data["name"],\n'
            '            description=form.cleaned_data["description"],\n'
            '            is_active=bool(form.cleaned_data["is_active"]),\n'
            "        )\n"
        ),
        "urls.py": (
            f'"""URL patterns for apps.{name}."""\n\n'
            "from django.urls import path\n\n"
            f"from apps.{name}.views import (\n"
            f"    {model}CreateView,\n"
            f"    {model}EditView,\n"
            f"    {model}ListView,\n"
            ")\n\n"
            f'app_name = "{name}"\n\n'
            "urlpatterns = [\n"
            f'    path("", {model}ListView.as_view(), name="item_list"),\n'
            f'    path("create/", {model}CreateView.as_view(), name="item_create"),\n'
            f'    path("<int:pk>/edit/", {model}EditView.as_view(), name="item_edit"),\n'
            "]\n"
        ),
        "menus.py": (
            f'"""Self-registered sidebar menu for apps.{name}."""\n\n'
            "from django.utils.translation import gettext_lazy as _\n\n"
            "from apps.core.registry import MenuItem, menu_registry\n\n"
            "menu_registry.register(\n"
            "    MenuItem(\n"
            f'        key="{name}.items",\n'
            '        group="business",\n'
            '        group_label=_("业务模块"),\n'
            "        group_order=20,\n"
            f'        label=_("{title}"),\n'
            f'        url_name="{name}:item_list",\n'
            '        icon="dot",\n'
            f'        permission="{name}.view_{model_lower}",\n'
            "        order=20,\n"
            "    )\n"
            ")\n"
        ),
        "widgets.py": (
            f'"""Optional dashboard widgets for apps.{name}."""\n\n'
            "# Register DashboardWidget entries with apps.core.registry.dashboard_registry.\n"
        ),
        "admin.py": (
            f'"""Django Admin registration for apps.{name}."""\n\n'
            "from django.contrib import admin\n\n"
            f"from apps.{name}.models import {model}\n\n\n"
            f"@admin.register({model})\n"
            f"class {model}Admin(admin.ModelAdmin):\n"
            '    list_display = ("name", "is_active", "created_at")\n'
            '    search_fields = ("name",)\n'
        ),
        f"templates/{name}/item_list.html": list_tpl,
        f"templates/{name}/partials/item_table.html": table_tpl,
        f"templates/{name}/partials/item_form_modal.html": modal_tpl,
        "tests/__init__.py": f'"""Tests for apps.{name}."""\n',
        f"tests/test_{name}.py": (
            f'"""Baseline tests for generated module apps.{name}."""\n\n'
            "import pytest\n\n"
            "from apps.accounts.tests.factories import UserFactory\n"
            f"from apps.{name}.services import create_item\n\n\n"
            "@pytest.mark.django_db\n"
            "def test_create_item_service():\n"
            "    actor = UserFactory(is_superuser=True)\n"
            '    obj = create_item(actor=actor, name="示例条目")\n'
            "    assert obj.pk is not None\n"
        ),
    }


class Command(BaseCommand):
    help = "Generate a zero-invasion business module skeleton under apps/<name>/"

    def add_arguments(self, parser) -> None:
        parser.add_argument("name", type=str, help="Module name (lowercase snake_case identifier)")
        parser.add_argument(
            "--title",
            type=str,
            default="",
            help="Human-readable Chinese/English display title for menus and pages",
        )
        parser.add_argument(
            "--target-dir",
            type=str,
            default="",
            help="Override output base directory (defaults to <BASE_DIR>/apps)",
        )

    def handle(self, *args, **options) -> None:
        name = options["name"].strip()
        if not _MODULE_NAME_RE.match(name) or keyword.iskeyword(name) or name in _RESERVED_NAMES:
            raise CommandError(
                f"Invalid module name {name!r}: must be lowercase snake_case and not reserved."
            )

        base_dir = (
            Path(options["target_dir"])
            if options["target_dir"]
            else Path(settings.BASE_DIR) / "apps"
        )
        module_dir = base_dir / name
        if module_dir.exists():
            raise CommandError(f"Target module directory already exists: {module_dir}")

        title = options["title"].strip() or _to_pascal(name)
        files = _render_files(name, title)
        for rel_path, content in files.items():
            full_path = module_dir / rel_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")

        self.stdout.write(self.style.SUCCESS(f"Created zero-invasion module at {module_dir}"))
        self.stdout.write(
            "\nNext 3 steps to mount this module (zero core code edits):\n"
            f'  1. Add "apps.{name}" to BUSINESS_APPS in config/settings/base.py\n'
            f'  2. Mount path("{name}/", include("apps.{name}.urls")) in config/urls.py\n'
            f"  3. Run: uv run python manage.py makemigrations {name} && migrate\n"
        )
