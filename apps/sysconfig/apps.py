"""AppConfig for apps.sysconfig."""

from django.apps import AppConfig


class SysConfigConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sysconfig"
    verbose_name = "System Configuration & Dictionaries"
