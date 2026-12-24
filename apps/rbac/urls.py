"""URL patterns for apps.rbac."""

from django.urls import path

from apps.rbac.views import (
    RoleCreateView,
    RoleDeleteView,
    RoleEditView,
    RoleListView,
    UserCreateView,
    UserEditView,
    UserListView,
    UserResetPasswordView,
    UserToggleActiveView,
)

app_name = "rbac"

urlpatterns = [
    path("users/", UserListView.as_view(), name="user_list"),
    path("users/create/", UserCreateView.as_view(), name="user_create"),
    path("users/<int:pk>/edit/", UserEditView.as_view(), name="user_edit"),
    path(
        "users/<int:pk>/reset-password/",
        UserResetPasswordView.as_view(),
        name="user_reset_password",
    ),
    path(
        "users/<int:pk>/toggle-active/",
        UserToggleActiveView.as_view(),
        name="user_toggle_active",
    ),
    path("roles/", RoleListView.as_view(), name="role_list"),
    path("roles/create/", RoleCreateView.as_view(), name="role_create"),
    path("roles/<int:pk>/edit/", RoleEditView.as_view(), name="role_edit"),
    path("roles/<int:pk>/delete/", RoleDeleteView.as_view(), name="role_delete"),
]
