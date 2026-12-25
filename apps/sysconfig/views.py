"""HTMX CRUD views for data dictionaries and typed system settings (dogfooding M5 Kit)."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.core.htmx import add_hx_trigger, toast_response
from apps.core.views import BaseListViewMixin, HTMXModalFormMixin, PermissionAccessMixin
from apps.sysconfig.forms import DictItemForm, DictTypeForm, SystemSettingForm
from apps.sysconfig.models import DictItem, DictType, SystemSetting
from apps.sysconfig.selectors import list_dict_items, list_dict_types, list_system_settings
from apps.sysconfig.services import (
    create_dict_item,
    create_dict_type,
    create_system_setting,
    delete_dict_item,
    delete_dict_type,
    delete_system_setting,
    reorder_dict_items,
    update_dict_item,
    update_dict_type,
    update_system_setting,
)


class DictTypeListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):
    """Searchable, sortable dictionary type list with streaming CSV export."""

    permission_required = "sysconfig.view_dicttype"
    template_name = "sysconfig/dict_list.html"
    partial_template_name = "sysconfig/partials/dict_table.html"
    context_object_list_name = "dict_types"
    allowed_sort_fields = ("code", "name", "item_count", "updated_at")
    default_sort = "code"
    export_filename = "dictionaries.csv"
    export_fields = (
        ("字典编码", "code"),
        ("字典名称", "name"),
        ("描述", "description"),
        ("字典项数", "item_count"),
        ("启用状态", "is_active"),
        ("更新时间", "updated_at"),
    )

    def get_base_queryset(self):
        return list_dict_types(
            query=self.request.GET.get("q", "").strip(),
            status=self.request.GET.get("status", "").strip(),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.request.GET.get("q", "").strip(),
                "status": self.request.GET.get("status", "").strip(),
            }
        )
        return context


class DictTypeCreateView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.add_dicttype"
    template_name = "sysconfig/partials/dict_form_modal.html"
    form_class = DictTypeForm
    success_message = _("数据字典已创建")

    def get_extra_context(self):
        return {"mode": "create"}

    def perform_save(self, form):
        create_dict_type(
            actor=self.request.user,
            code=form.cleaned_data["code"],
            name=form.cleaned_data["name"],
            description=form.cleaned_data["description"],
            is_active=bool(form.cleaned_data["is_active"]),
        )


class DictTypeEditView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.change_dicttype"
    template_name = "sysconfig/partials/dict_form_modal.html"
    form_class = DictTypeForm
    success_message = _("数据字典已更新")

    def _get_obj(self) -> DictType:
        if not hasattr(self, "_dict_type"):
            self._dict_type = get_object_or_404(DictType, pk=self.kwargs["pk"])
        return self._dict_type

    def get_form_kwargs(self):
        obj = self._get_obj()
        return {
            "instance": obj,
            "initial": {
                "code": obj.code,
                "name": obj.name,
                "description": obj.description,
                "is_active": obj.is_active,
            },
        }

    def get_extra_context(self):
        return {"mode": "edit", "dict_type": self._get_obj()}

    def perform_save(self, form):
        update_dict_type(
            actor=self.request.user,
            dict_type=self._get_obj(),
            name=form.cleaned_data["name"],
            description=form.cleaned_data["description"],
            is_active=bool(form.cleaned_data["is_active"]),
        )


class DictTypeDeleteView(PermissionAccessMixin, View):
    permission_required = "sysconfig.delete_dicttype"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        obj = get_object_or_404(DictType, pk=pk)
        delete_dict_type(actor=request.user, dict_type=obj)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("数据字典已删除"), level="success")


class DictItemListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):
    """Manage DictItem entries under a specific DictType."""

    permission_required = "sysconfig.view_dicttype"
    template_name = "sysconfig/dict_item_list.html"
    partial_template_name = "sysconfig/partials/dict_item_table.html"
    context_object_list_name = "items"
    allowed_sort_fields = ("sort_order", "value", "label")
    default_sort = "sort_order"

    def _get_dict_type(self) -> DictType:
        if not hasattr(self, "_dict_type"):
            self._dict_type = get_object_or_404(DictType, pk=self.kwargs["type_pk"])
        return self._dict_type

    def get_base_queryset(self):
        return list_dict_items(
            dict_type=self._get_dict_type(),
            query=self.request.GET.get("q", "").strip(),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "dict_type": self._get_dict_type(),
                "q": self.request.GET.get("q", "").strip(),
            }
        )
        return context


class DictItemCreateView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.add_dictitem"
    template_name = "sysconfig/partials/dict_item_form_modal.html"
    form_class = DictItemForm
    success_message = _("字典项已添加")

    def _get_dict_type(self) -> DictType:
        if not hasattr(self, "_dict_type"):
            self._dict_type = get_object_or_404(DictType, pk=self.kwargs["type_pk"])
        return self._dict_type

    def get_form_kwargs(self):
        return {"dict_type": self._get_dict_type()}

    def get_extra_context(self):
        return {"mode": "create", "dict_type": self._get_dict_type()}

    def perform_save(self, form):
        create_dict_item(
            actor=self.request.user,
            dict_type=self._get_dict_type(),
            value=form.cleaned_data["value"],
            label=form.cleaned_data["label"],
            badge_style=form.cleaned_data["badge_style"],
            sort_order=form.cleaned_data["sort_order"],
            is_active=bool(form.cleaned_data["is_active"]),
        )


class DictItemEditView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.change_dictitem"
    template_name = "sysconfig/partials/dict_item_form_modal.html"
    form_class = DictItemForm
    success_message = _("字典项已更新")

    def _get_item(self) -> DictItem:
        if not hasattr(self, "_item"):
            self._item = get_object_or_404(
                DictItem.objects.select_related("dict_type"),
                pk=self.kwargs["pk"],
            )
        return self._item

    def get_form_kwargs(self):
        item = self._get_item()
        return {
            "dict_type": item.dict_type,
            "instance": item,
            "initial": {
                "value": item.value,
                "label": item.label,
                "badge_style": item.badge_style,
                "sort_order": item.sort_order,
                "is_active": item.is_active,
            },
        }

    def get_extra_context(self):
        item = self._get_item()
        return {"mode": "edit", "dict_type": item.dict_type, "item": item}

    def perform_save(self, form):
        update_dict_item(
            actor=self.request.user,
            item=self._get_item(),
            value=form.cleaned_data["value"],
            label=form.cleaned_data["label"],
            badge_style=form.cleaned_data["badge_style"],
            sort_order=form.cleaned_data["sort_order"],
            is_active=bool(form.cleaned_data["is_active"]),
        )


class DictItemDeleteView(PermissionAccessMixin, View):
    permission_required = "sysconfig.delete_dictitem"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        item = get_object_or_404(DictItem.objects.select_related("dict_type"), pk=pk)
        delete_dict_item(actor=request.user, item=item)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("字典项已删除"), level="success")


class DictItemReorderView(PermissionAccessMixin, View):
    """Persist drag-and-drop row ordering from SortableJS via HTMX POST."""

    permission_required = "sysconfig.change_dictitem"

    def post(self, request: HttpRequest, type_pk: int) -> HttpResponse:
        dict_type = get_object_or_404(DictType, pk=type_pk)
        raw_ids = request.POST.getlist("item_ids")
        ordered_ids: list[int] = []
        for token in raw_ids:
            try:
                ordered_ids.append(int(token))
            except (TypeError, ValueError):
                continue

        reorder_dict_items(actor=request.user, dict_type=dict_type, ordered_ids=ordered_ids)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("排序已保存"), level="success")


class SystemSettingListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):
    """Typed dynamic system settings list with masked secret display & CSV export."""

    permission_required = "sysconfig.view_systemsetting"
    template_name = "sysconfig/setting_list.html"
    partial_template_name = "sysconfig/partials/setting_table.html"
    context_object_list_name = "settings_list"
    allowed_sort_fields = ("key", "value_type", "updated_at")
    default_sort = "key"
    export_filename = "system_settings.csv"
    # Security guardrail: export masked_value ONLY, never raw secret plaintext
    export_fields = (
        ("配置键", "key"),
        ("值类型", "value_type"),
        ("配置值", "masked_value"),
        ("敏感配置", "is_secret"),
        ("说明", "description"),
        ("更新时间", "updated_at"),
    )

    def get_base_queryset(self):
        return list_system_settings(
            query=self.request.GET.get("q", "").strip(),
            value_type=self.request.GET.get("value_type", "").strip(),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.request.GET.get("q", "").strip(),
                "value_type": self.request.GET.get("value_type", "").strip(),
                "value_type_choices": SystemSetting.ValueType.choices,
            }
        )
        return context


class SystemSettingCreateView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.add_systemsetting"
    template_name = "sysconfig/partials/setting_form_modal.html"
    form_class = SystemSettingForm
    success_message = _("系统配置已创建")

    def get_extra_context(self):
        return {"mode": "create"}

    def perform_save(self, form):
        create_system_setting(
            actor=self.request.user,
            key=form.cleaned_data["key"],
            value_type=form.cleaned_data["value_type"],
            raw_value=form.cleaned_data["raw_value"],
            is_secret=bool(form.cleaned_data["is_secret"]),
            description=form.cleaned_data["description"],
        )


class SystemSettingEditView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "sysconfig.change_systemsetting"
    template_name = "sysconfig/partials/setting_form_modal.html"
    form_class = SystemSettingForm
    success_message = _("系统配置已更新")

    def _get_obj(self) -> SystemSetting:
        if not hasattr(self, "_setting_obj"):
            self._setting_obj = get_object_or_404(SystemSetting, pk=self.kwargs["pk"])
        return self._setting_obj

    def get_form_kwargs(self):
        obj = self._get_obj()
        return {
            "instance": obj,
            "initial": {
                "key": obj.key,
                "value_type": obj.value_type,
                # Never leak secret plaintext into edit modal HTML
                "raw_value": "" if obj.is_secret else obj.raw_value,
                "is_secret": obj.is_secret,
                "description": obj.description,
            },
        }

    def get_extra_context(self):
        return {"mode": "edit", "setting_obj": self._get_obj()}

    def perform_save(self, form):
        update_system_setting(
            actor=self.request.user,
            setting_obj=self._get_obj(),
            value_type=form.cleaned_data["value_type"],
            raw_value=form.cleaned_data["raw_value"],
            is_secret=bool(form.cleaned_data["is_secret"]),
            description=form.cleaned_data["description"],
        )


class SystemSettingDeleteView(PermissionAccessMixin, View):
    permission_required = "sysconfig.delete_systemsetting"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        obj = get_object_or_404(SystemSetting, pk=pk)
        delete_system_setting(actor=request.user, setting_obj=obj)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("系统配置已删除"), level="success")
