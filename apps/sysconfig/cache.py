"""Redis/cache helpers for data dictionaries and typed system settings (explicit key eviction)."""

from typing import Any

from django.core.cache import cache

from apps.sysconfig.models import DictItem, DictType, SystemSetting

SYSCONFIG_CACHE_TTL_SECONDS = 30 * 60
SITE_BRAND_CACHE_KEY = "sysconfig:site_brand"
SITE_BRAND_SETTING_KEYS: tuple[str, ...] = (
    "site_name",
    "site_title",
    "site_subtitle",
    "site_logo_text",
    "site_logo_url",
    "site_footer_text",
)


def dict_cache_key(code: str) -> str:
    return f"sysconfig:dict:{code.strip().lower()}"


def setting_cache_key(key: str) -> str:
    return f"sysconfig:setting:{key.strip().lower()}"


def get_dict_items(code: str) -> list[dict[str, str]]:
    """Return cached active items for an active DictType."""
    clean_code = (code or "").strip().lower()
    if not clean_code:
        return []

    cache_key = dict_cache_key(clean_code)
    cached = cache.get(cache_key)
    if cached is not None:
        return list(cached)

    exists_active = DictType.objects.filter(code=clean_code, is_active=True).exists()
    if not exists_active:
        items: list[dict[str, str]] = []
    else:
        rows = (
            DictItem.objects.filter(dict_type__code=clean_code, is_active=True)
            .order_by("sort_order", "id")
            .values("value", "label", "badge_style")
        )
        items = list(rows)

    cache.set(cache_key, items, timeout=SYSCONFIG_CACHE_TTL_SECONDS)
    return items


def get_dict_choices(code: str) -> list[tuple[str, str]]:
    """Return `(value, label)` tuples suitable for Django ChoiceField / form selects."""
    return [(item["value"], item["label"]) for item in get_dict_items(code)]


def get_dict_item(code: str, value: Any) -> dict[str, str] | None:
    """Lookup a single active dictionary item by code and stored value."""
    target = str(value)
    for item in get_dict_items(code):
        if item["value"] == target:
            return item
    return None


def get_setting(key: str, default: Any = None, *, include_secret: bool = True) -> Any:
    """Return a cached typed SystemSetting value, falling back to default if missing."""
    clean_key = (key or "").strip().lower()
    if not clean_key:
        return default

    cache_key = setting_cache_key(clean_key)
    cached = cache.get(cache_key)
    if cached is None:
        obj = SystemSetting.objects.filter(key=clean_key).first()
        if obj is None:
            cached = {"found": False, "is_secret": False, "value": None}
        else:
            cached = {"found": True, "is_secret": obj.is_secret, "value": obj.typed_value()}
        cache.set(cache_key, cached, timeout=SYSCONFIG_CACHE_TTL_SECONDS)

    if not cached["found"]:
        return default
    if cached["is_secret"] and not include_secret:
        return default
    return cached["value"]


def get_site_brand_overrides() -> dict[str, str]:
    """Batch-fetch all non-secret site_* branding overrides in 1 query with 1 Redis key."""
    cached = cache.get(SITE_BRAND_CACHE_KEY)
    if cached is not None:
        return dict(cached)

    rows = SystemSetting.objects.filter(
        key__in=SITE_BRAND_SETTING_KEYS,
        is_secret=False,
    ).only("key", "value_type", "raw_value")
    overrides: dict[str, str] = {}
    for obj in rows:
        val = obj.typed_value()
        if val is not None:
            text = str(val).strip()
            if text:
                overrides[obj.key] = text

    cache.set(SITE_BRAND_CACHE_KEY, overrides, timeout=SYSCONFIG_CACHE_TTL_SECONDS)
    return overrides


def invalidate_dict_cache(code: str) -> None:
    """Evict a single dictionary cache key explicitly."""
    if code:
        cache.delete(dict_cache_key(code))


def invalidate_setting_cache(key: str) -> None:
    """Evict a single system setting cache key (plus site_brand aggregate when applicable)."""
    if key:
        clean = key.strip().lower()
        cache.delete(setting_cache_key(clean))
        if clean in SITE_BRAND_SETTING_KEYS:
            cache.delete(SITE_BRAND_CACHE_KEY)
