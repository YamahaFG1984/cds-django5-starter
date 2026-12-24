"""HTMX-driven CRUD views for RBAC users and roles."""

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.models import User
from apps.core.htmx import add_hx_trigger, htmx_error_response, toast_response
from apps.core.views import BaseListViewMixin
from apps.rbac.forms import (
    ManagedUserCreateForm,
    ManagedUserResetPasswordForm,
    ManagedUserUpdateForm,
    RoleForm,
)
from apps.rbac.models import Role
from apps.rbac.selectors import get_grouped_permissions, list_roles, list_users
from apps.rbac.services import (
    RBACDomainError,
    create_managed_user,
    create_role,
    delete_role,
    reset_managed_user_password,
    toggle_user_active,
    update_managed_user,
    update_role,
)

PAGE_SIZE = 15


class RBACAccessMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Require authentication and explicit Django permission (403 on denial)."""

    raise_exception = True

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            self.raise_exception = False
        return super().handle_no_permission()


class UserListView(RBACAccessMixin, BaseListViewMixin, TemplateView):
    """Searchable, filterable, sortable, paginated user list with safe CSV export."""

    permission_required = "accounts.view_user"
    template_name = "rbac/user_list.html"
    partial_template_name = "rbac/partials/user_table.html"
    paginate_by = PAGE_SIZE
    context_object_list_name = "users"
    allowed_sort_fields = ("username", "email", "date_joined", "last_login")
    default_sort = "-date_joined"
    export_filename = "users.csv"
    export_fields = (
        ("用户名", "username"),
        ("显示名称", "full_display_name"),
        ("邮箱", "email"),
        ("手机号", "phone"),
        ("启用状态", "is_active"),
        ("角色", lambda u: ", ".join(r.name for r in u.rbac_roles.all())),
        ("创建时间", "date_joined"),
        ("最近登录", "last_login"),
    )

    def get_base_queryset(self):
        q = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "").strip()
        role_raw = self.request.GET.get("role", "").strip()
        role_id = int(role_raw) if role_raw.isdigit() else None
        return list_users(query=q, status=status, role_id=role_id)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        role_raw = self.request.GET.get("role", "").strip()
        context.update(
            {
                "roles": Role.objects.all().order_by("code"),
                "q": self.request.GET.get("q", "").strip(),
                "status": self.request.GET.get("status", "").strip(),
                "selected_role_id": int(role_raw) if role_raw.isdigit() else None,
            }
        )
        return context


class UserCreateView(RBACAccessMixin, View):
    """HTMX modal view to create a new user with initial roles."""

    permission_required = "accounts.add_user"
    template_name = "rbac/partials/user_form_modal.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        form = ManagedUserCreateForm()
        return render(request, self.template_name, {"form": form, "mode": "create"})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = ManagedUserCreateForm(request.POST)
        if form.is_valid():
            create_managed_user(
                actor=request.user,
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
                display_name=form.cleaned_data["display_name"],
                phone=form.cleaned_data["phone"],
                is_active=bool(form.cleaned_data["is_active"]),
                role_ids=[r.pk for r in form.cleaned_data["roles"]],
            )
            response = HttpResponse(status=204)
            add_hx_trigger(response, "closeModal", True)
            add_hx_trigger(response, "refreshTable", True)
            return toast_response(response, _("用户已创建"), level="success")
        return render(request, self.template_name, {"form": form, "mode": "create"}, status=422)


class UserEditView(RBACAccessMixin, View):
    """HTMX modal view to update user profile, active state, and role assignments."""

    permission_required = "accounts.change_user"
    template_name = "rbac/partials/user_form_modal.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        target_user = get_object_or_404(User.objects.prefetch_related("rbac_roles"), pk=pk)
        form = ManagedUserUpdateForm(
            target_user=target_user,
            initial={
                "display_name": target_user.display_name,
                "email": target_user.email,
                "phone": target_user.phone,
                "is_active": target_user.is_active,
                "roles": list(target_user.rbac_roles.values_list("pk", flat=True)),
            },
        )
        return render(
            request,
            self.template_name,
            {"form": form, "mode": "edit", "target_user": target_user},
        )

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        target_user = get_object_or_404(User.objects.prefetch_related("rbac_roles"), pk=pk)
        form = ManagedUserUpdateForm(request.POST, target_user=target_user)
        if form.is_valid():
            try:
                update_managed_user(
                    actor=request.user,
                    target_user=target_user,
                    display_name=form.cleaned_data["display_name"],
                    email=form.cleaned_data["email"],
                    phone=form.cleaned_data["phone"],
                    is_active=bool(form.cleaned_data["is_active"]),
                    role_ids=[r.pk for r in form.cleaned_data["roles"]],
                )
            except RBACDomainError as exc:
                form.add_error(None, str(exc))
            else:
                response = HttpResponse(status=204)
                add_hx_trigger(response, "closeModal", True)
                add_hx_trigger(response, "refreshTable", True)
                return toast_response(response, _("用户信息与角色已更新"), level="success")
        return render(
            request,
            self.template_name,
            {"form": form, "mode": "edit", "target_user": target_user},
            status=422,
        )


class UserResetPasswordView(RBACAccessMixin, View):
    """HTMX modal view to reset a managed user's password."""

    permission_required = "accounts.change_user"
    template_name = "rbac/partials/user_reset_password_modal.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        target_user = get_object_or_404(User, pk=pk)
        form = ManagedUserResetPasswordForm(target_user=target_user)
        return render(request, self.template_name, {"form": form, "target_user": target_user})

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        target_user = get_object_or_404(User, pk=pk)
        form = ManagedUserResetPasswordForm(request.POST, target_user=target_user)
        if form.is_valid():
            reset_managed_user_password(
                actor=request.user,
                target_user=target_user,
                new_password=form.cleaned_data["new_password1"],
            )
            response = HttpResponse(status=204)
            add_hx_trigger(response, "closeModal", True)
            return toast_response(response, _("用户密码已重置"), level="success")
        return render(
            request,
            self.template_name,
            {"form": form, "target_user": target_user},
            status=422,
        )


class UserToggleActiveView(RBACAccessMixin, View):
    """HTMX POST action to enable/disable a user with self-lockout protection."""

    permission_required = "accounts.change_user"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        target_user = get_object_or_404(User, pk=pk)
        try:
            updated = toggle_user_active(actor=request.user, target_user=target_user)
        except RBACDomainError as exc:
            return htmx_error_response(str(exc), status=400, level="warning")

        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        msg = _("已启用用户 %(u)s") if updated.is_active else _("已停用用户 %(u)s")
        return toast_response(response, msg % {"u": updated.username}, level="success")


class RoleListView(RBACAccessMixin, BaseListViewMixin, TemplateView):
    """Searchable, filterable, sortable role list with annotated counts and CSV export."""

    permission_required = "rbac.view_role"
    template_name = "rbac/role_list.html"
    partial_template_name = "rbac/partials/role_table.html"
    paginate_by = PAGE_SIZE
    context_object_list_name = "roles"
    allowed_sort_fields = ("code", "name", "user_count", "perm_count", "created_at")
    default_sort = "code"
    export_filename = "roles.csv"
    export_fields = (
        ("角色编码", "code"),
        ("角色名称", "name"),
        ("描述", "description"),
        ("权限数", "perm_count"),
        ("用户数", "user_count"),
        ("启用状态", "is_active"),
        ("系统内置", "is_builtin"),
    )

    def get_base_queryset(self):
        return list_roles(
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


class RoleCreateView(RBACAccessMixin, View):
    """HTMX modal view to create a role with grouped permission matrix."""

    permission_required = "rbac.add_role"
    template_name = "rbac/partials/role_form_modal.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(
            request,
            self.template_name,
            {
                "form": RoleForm(),
                "mode": "create",
                "grouped_permissions": get_grouped_permissions(),
                "selected_perm_ids": set(),
            },
        )

    def post(self, request: HttpRequest) -> HttpResponse:
        form = RoleForm(request.POST)
        selected_ids = {int(pid) for pid in request.POST.getlist("permissions") if pid.isdigit()}
        if form.is_valid():
            create_role(
                actor=request.user,
                code=form.cleaned_data["code"],
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                is_active=bool(form.cleaned_data["is_active"]),
                permission_ids=[p.pk for p in form.cleaned_data["permissions"]],
            )
            response = HttpResponse(status=204)
            add_hx_trigger(response, "closeModal", True)
            add_hx_trigger(response, "refreshTable", True)
            return toast_response(response, _("角色已创建"), level="success")
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "mode": "create",
                "grouped_permissions": get_grouped_permissions(),
                "selected_perm_ids": selected_ids,
            },
            status=422,
        )


class RoleEditView(RBACAccessMixin, View):
    """HTMX modal view to edit role details and permission matrix."""

    permission_required = "rbac.change_role"
    template_name = "rbac/partials/role_form_modal.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        role = get_object_or_404(Role.objects.prefetch_related("permissions"), pk=pk)
        selected_ids = set(role.permissions.values_list("pk", flat=True))
        form = RoleForm(
            role=role,
            initial={
                "code": role.code,
                "name": role.name,
                "description": role.description,
                "is_active": role.is_active,
                "permissions": list(selected_ids),
            },
        )
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "mode": "edit",
                "role": role,
                "grouped_permissions": get_grouped_permissions(),
                "selected_perm_ids": selected_ids,
            },
        )

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        role = get_object_or_404(Role.objects.prefetch_related("permissions"), pk=pk)
        form = RoleForm(request.POST, role=role)
        selected_ids = {int(pid) for pid in request.POST.getlist("permissions") if pid.isdigit()}
        if form.is_valid():
            try:
                update_role(
                    actor=request.user,
                    role=role,
                    name=form.cleaned_data["name"],
                    description=form.cleaned_data["description"],
                    is_active=bool(form.cleaned_data["is_active"]),
                    permission_ids=[p.pk for p in form.cleaned_data["permissions"]],
                )
            except RBACDomainError as exc:
                form.add_error(None, str(exc))
            else:
                response = HttpResponse(status=204)
                add_hx_trigger(response, "closeModal", True)
                add_hx_trigger(response, "refreshTable", True)
                return toast_response(response, _("角色与权限已更新"), level="success")
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "mode": "edit",
                "role": role,
                "grouped_permissions": get_grouped_permissions(),
                "selected_perm_ids": selected_ids,
            },
            status=422,
        )


class RoleDeleteView(RBACAccessMixin, View):
    """HTMX POST view to delete a non-builtin role."""

    permission_required = "rbac.delete_role"

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        role = get_object_or_404(Role, pk=pk)
        try:
            delete_role(actor=request.user, role=role)
        except RBACDomainError as exc:
            return htmx_error_response(str(exc), status=400, level="warning")

        response = HttpResponse(status=204)
        add_hx_trigger(response, "refreshTable", True)
        return toast_response(response, _("角色已删除"), level="success")
