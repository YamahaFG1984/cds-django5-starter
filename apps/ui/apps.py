"""AppConfig for apps.ui."""

from django.apps import AppConfig


class UIConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ui"
    verbose_name = "Admin UI Shell"
