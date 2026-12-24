"""HTMX CRUD views for apps.demo reusing BaseListViewMixin and HTMXModalFormMixin."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.core.htmx import add_hx_trigger, toast_response
from apps.core.views import BaseListViewMixin, HTMXModalFormMixin, PermissionAccessMixin
from apps.demo.forms import AnnouncementForm, get_announcement_level_choices
from apps.demo.models import Announcement
from apps.demo.selectors import list_announcements
from apps.demo.services import (
    create_announcement,
    delete_announcement,
    toggle_announcement_publish,
    update_announcement,
)


class AnnouncementListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):
    """Reference business CRUD list with search, filters, sorting, pagination, and CSV export."""

    permission_required = "demo.view_announcement"
    template_name = "demo/announcement_list.html"
    partial_template_name = "demo/partials/announcement_table.html"
    context_object_list_name = "announcements"
    allowed_sort_fields = ("title", "level", "is_pinned", "created_at", "published_at")
    default_sort = "-created_at"
    export_filename = "announcements.csv"
    export_fields = (
        ("公开 ID", "public_id"),
        ("标题", "title"),
        ("级别", "level"),
        ("置顶", "is_pinned"),
        ("已发布", "is_published"),
        ("发布人", "author.username"),
        ("创建时间", "created_at"),
    )

    def get_base_queryset(self):
        return list_announcements(
            query=self.request.GET.get("q", "").strip(),
            level=self.request.GET.get("level", "").strip(),
            published=self.request.GET.get("published", "").strip(),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.request.GET.get("q", "").strip(),
                "level": self.request.GET.get("level", "").strip(),
                "published": self.request.GET.get("published", "").strip(),
                "level_choices": get_announcement_level_choices(),
            }
        )
        return context


class AnnouncementCreateView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "demo.add_announcement"
    template_name = "demo/partials/announcement_form_modal.html"
    form_class = AnnouncementForm
    success_message = _("公告已发布")

    def get_extra_context(self):
        return {"mode": "create"}

    def perform_save(self, form):
        create_announcement(
            actor=self.request.user,
            title=form.cleaned_data["title"],
            level=form.cleaned_data["level"],
            content=form.cleaned_data["content"],
            is_pinned=bool(form.cleaned_data["is_pinned"]),
            is_published=bool(form.cleaned_data["is_published"]),
        )


class AnnouncementEditView(PermissionAccessMixin, HTMXModalFormMixin, View):
    permission_required = "demo.change_announcement"
    template_name = "demo/partials/announcement_form_modal.html"
    form_class = AnnouncementForm
    success_message = _("公告已更新")

    def _get_obj(self) -> Announcement:
        if not hasattr(self, "_obj"):
            self._obj = get_object_or_404(Announcement, pk=self.kwargs["pk"])
        return self._obj

    def get_form_kwargs(self):
        obj = self._get_obj()
        return {
            "initial": {
                "title": obj.title,
                "level": obj.level,
                "content": obj.content,
                "is_pinned": obj.is_pinned,
                "is_published": obj.is_published,
            }
        }

    def get_extra_context(self):
        return {"mode": "edit", "announcement": self._get_obj()}

    def perform_save(self, form):
        update_announcement(
            actor=self.request.user,
            announcement=self._get_obj(),
            title=form.cleaned_data["title"],
            level=form.cleaned_data["level"],
            content=form.cleaned_data["content"],
            is_pinned=bool(form.cleaned_data["is_pinned"]),
            is_published=bool(form.cleaned_data["is_published"]),
        )


class AnnouncementTogglePublishView(PermissionAccessMixin, View):
    permission_required = "demo.change_announcement"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        obj = get_object_or_404(Announcement, pk=pk)
        updated = toggle_announcement_publish(actor=request.user, announcement=obj)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        msg = _("公告已发布") if updated.is_published else _("公告已撤回为草稿")
        return toast_response(response, msg, level="success")


class AnnouncementDeleteView(PermissionAccessMixin, View):
    permission_required = "demo.delete_announcement"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        obj = get_object_or_404(Announcement, pk=pk)
        delete_announcement(actor=request.user, announcement=obj)
        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("公告已删除"), level="success")
