"""URL patterns for apps.sysconfig."""

from django.urls import path

from apps.sysconfig.views import (
    DictItemCreateView,
    DictItemDeleteView,
    DictItemEditView,
    DictItemListView,
    DictItemReorderView,
    DictTypeCreateView,
    DictTypeDeleteView,
    DictTypeEditView,
    DictTypeListView,
    SystemSettingCreateView,
    SystemSettingDeleteView,
    SystemSettingEditView,
    SystemSettingListView,
)

app_name = "sysconfig"

urlpatterns = [
    path("dicts/", DictTypeListView.as_view(), name="dict_list"),
    path("dicts/create/", DictTypeCreateView.as_view(), name="dict_create"),
    path("dicts/<int:pk>/edit/", DictTypeEditView.as_view(), name="dict_edit"),
    path("dicts/<int:pk>/delete/", DictTypeDeleteView.as_view(), name="dict_delete"),
    path("dicts/<int:type_pk>/items/", DictItemListView.as_view(), name="dict_item_list"),
    path(
        "dicts/<int:type_pk>/items/create/", DictItemCreateView.as_view(), name="dict_item_create"
    ),
    path(
        "dicts/<int:type_pk>/items/reorder/",
        DictItemReorderView.as_view(),
        name="dict_item_reorder",
    ),
    path("dicts/items/<int:pk>/edit/", DictItemEditView.as_view(), name="dict_item_edit"),
    path("dicts/items/<int:pk>/delete/", DictItemDeleteView.as_view(), name="dict_item_delete"),
    path("settings/", SystemSettingListView.as_view(), name="setting_list"),
    path("settings/create/", SystemSettingCreateView.as_view(), name="setting_create"),
    path("settings/<int:pk>/edit/", SystemSettingEditView.as_view(), name="setting_edit"),
    path("settings/<int:pk>/delete/", SystemSettingDeleteView.as_view(), name="setting_delete"),
]
