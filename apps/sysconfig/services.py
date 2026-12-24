"""Pure write services for apps.sysconfig (zero HttpRequest — ADR-007 & ADR-012)."""

from django.db import transaction

from apps.accounts.models import User
from apps.sysconfig.cache import invalidate_dict_cache, invalidate_setting_cache
from apps.sysconfig.models import DictItem, DictType, SystemSetting


@transaction.atomic
def create_dict_type(
    *,
    actor: User,
    code: str,
    name: str,
    description: str = "",
    is_active: bool = True,
) -> DictType:
    obj = DictType(
        code=code.strip().lower(),
        name=name.strip(),
        description=description.strip(),
        is_active=is_active,
    )
    obj.full_clean()
    obj.save()
    dict_code = obj.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    return obj


@transaction.atomic
def update_dict_type(
    *,
    actor: User,
    dict_type: DictType,
    name: str,
    description: str = "",
    is_active: bool = True,
) -> DictType:
    dict_type.name = name.strip()
    dict_type.description = description.strip()
    dict_type.is_active = is_active
    dict_type.full_clean()
    dict_type.save(update_fields=["name", "description", "is_active", "updated_at"])
    dict_code = dict_type.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    return dict_type


@transaction.atomic
def delete_dict_type(*, actor: User, dict_type: DictType) -> None:
    dict_code = dict_type.code
    dict_type.delete()
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))


@transaction.atomic
def create_dict_item(
    *,
    actor: User,
    dict_type: DictType,
    value: str,
    label: str,
    badge_style: str = "neutral",
    sort_order: int = 100,
    is_active: bool = True,
) -> DictItem:
    item = DictItem(
        dict_type=dict_type,
        value=value.strip(),
        label=label.strip(),
        badge_style=badge_style,
        sort_order=sort_order,
        is_active=is_active,
    )
    item.full_clean()
    item.save()
    dict_code = dict_type.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    return item


@transaction.atomic
def update_dict_item(
    *,
    actor: User,
    item: DictItem,
    value: str,
    label: str,
    badge_style: str = "neutral",
    sort_order: int = 100,
    is_active: bool = True,
) -> DictItem:
    item.value = value.strip()
    item.label = label.strip()
    item.badge_style = badge_style
    item.sort_order = sort_order
    item.is_active = is_active
    item.full_clean()
    item.save()
    dict_code = item.dict_type.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    return item


@transaction.atomic
def delete_dict_item(*, actor: User, item: DictItem) -> None:
    dict_code = item.dict_type.code
    item.delete()
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))


@transaction.atomic
def create_system_setting(
    *,
    actor: User,
    key: str,
    value_type: str,
    raw_value: str,
    is_secret: bool = False,
    description: str = "",
) -> SystemSetting:
    obj = SystemSetting(
        key=key.strip().lower(),
        value_type=value_type,
        raw_value=raw_value,
        is_secret=is_secret,
        description=description.strip(),
    )
    obj.full_clean()
    obj.save()
    setting_key = obj.key
    transaction.on_commit(lambda: invalidate_setting_cache(setting_key))
    return obj


@transaction.atomic
def update_system_setting(
    *,
    actor: User,
    setting_obj: SystemSetting,
    value_type: str,
    raw_value: str | None,
    is_secret: bool,
    description: str = "",
) -> SystemSetting:
    """Update a setting; preserve existing secret value when raw_value is omitted/blank."""
    setting_obj.value_type = value_type
    setting_obj.is_secret = is_secret
    setting_obj.description = description.strip()

    # Keep stored secret intact if admin left the secret input empty during edit
    if raw_value is not None and (not setting_obj.is_secret or raw_value != ""):
        setting_obj.raw_value = raw_value

    setting_obj.full_clean()
    setting_obj.save()
    setting_key = setting_obj.key
    transaction.on_commit(lambda: invalidate_setting_cache(setting_key))
    return setting_obj


@transaction.atomic
def delete_system_setting(*, actor: User, setting_obj: SystemSetting) -> None:
    setting_key = setting_obj.key
    setting_obj.delete()
    transaction.on_commit(lambda: invalidate_setting_cache(setting_key))
