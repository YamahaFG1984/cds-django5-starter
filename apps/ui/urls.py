"""URL patterns for apps.ui."""

from django.urls import path

from apps.ui.views import HomeView, ShellModalPreviewView, ShellToastPreviewView

app_name = "ui"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("ui/preview/toast/", ShellToastPreviewView.as_view(), name="preview_toast"),
    path("ui/preview/modal/", ShellModalPreviewView.as_view(), name="preview_modal"),
]
