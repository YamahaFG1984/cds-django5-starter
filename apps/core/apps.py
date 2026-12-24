"""AppConfig for apps.core with automatic plugin registry discovery."""

from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Core Kernel"

    def ready(self) -> None:
        autodiscover_modules("menus")
        autodiscover_modules("widgets")
