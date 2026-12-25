"""Pure write services for apps.sysconfig (zero HttpRequest — ADR-007 & ADR-012)."""

from django.db import transaction

from apps.accounts.models import User
from apps.audit.services import build_changes_diff, record_audit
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
    record_audit(
        actor=actor,
        action="dict_type.create",
        target=obj,
        changes=build_changes_diff(
            {},
            {"code": obj.code, "name": obj.name, "is_active": obj.is_active},
        ),
    )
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
    before = {
        "name": dict_type.name,
        "description": dict_type.description,
        "is_active": dict_type.is_active,
    }
    dict_type.name = name.strip()
    dict_type.description = description.strip()
    dict_type.is_active = is_active
    dict_type.full_clean()
    dict_type.save(update_fields=["name", "description", "is_active", "updated_at"])
    after = {
        "name": dict_type.name,
        "description": dict_type.description,
        "is_active": dict_type.is_active,
    }
    dict_code = dict_type.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    record_audit(
        actor=actor,
        action="dict_type.update",
        target=dict_type,
        changes=build_changes_diff(before, after),
    )
    return dict_type


@transaction.atomic
def delete_dict_type(*, actor: User, dict_type: DictType) -> None:
    dict_code = dict_type.code
    obj_id = str(dict_type.pk)
    obj_repr = str(dict_type)
    before = {"code": dict_type.code, "name": dict_type.name}
    dict_type.delete()
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    record_audit(
        actor=actor,
        action="dict_type.delete",
        target_model="sysconfig.dicttype",
        target_id=obj_id,
        target_repr=obj_repr,
        changes=build_changes_diff(before, {}),
    )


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
    record_audit(
        actor=actor,
        action="dict_item.create",
        target=item,
        changes=build_changes_diff(
            {},
            {
                "value": item.value,
                "label": item.label,
                "badge_style": item.badge_style,
                "sort_order": item.sort_order,
                "is_active": item.is_active,
            },
        ),
    )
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
    before = {
        "value": item.value,
        "label": item.label,
        "badge_style": item.badge_style,
        "sort_order": item.sort_order,
        "is_active": item.is_active,
    }
    item.value = value.strip()
    item.label = label.strip()
    item.badge_style = badge_style
    item.sort_order = sort_order
    item.is_active = is_active
    item.full_clean()
    item.save()
    after = {
        "value": item.value,
        "label": item.label,
        "badge_style": item.badge_style,
        "sort_order": item.sort_order,
        "is_active": item.is_active,
    }
    dict_code = item.dict_type.code
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    record_audit(
        actor=actor,
        action="dict_item.update",
        target=item,
        changes=build_changes_diff(before, after),
    )
    return item


@transaction.atomic
def delete_dict_item(*, actor: User, item: DictItem) -> None:
    dict_code = item.dict_type.code
    obj_id = str(item.pk)
    obj_repr = str(item)
    before = {"value": item.value, "label": item.label}
    item.delete()
    transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
    record_audit(
        actor=actor,
        action="dict_item.delete",
        target_model="sysconfig.dictitem",
        target_id=obj_id,
        target_repr=obj_repr,
        changes=build_changes_diff(before, {}),
    )


@transaction.atomic
def reorder_dict_items(
    *,
    actor: User,
    dict_type: DictType,
    ordered_ids: list[int],
) -> int:
    """Persist dragged sort_order (10, 20, 30, ...) for items belonging to dict_type."""
    existing_map = {
        item.pk: item
        for item in DictItem.objects.filter(dict_type=dict_type).order_by("sort_order", "id")
    }
    before_order = [item.value for item in existing_map.values()]
    seen: set[int] = set()
    ordered_items: list[DictItem] = []

    for raw_id in ordered_ids:
        if raw_id in existing_map and raw_id not in seen:
            seen.add(raw_id)
            ordered_items.append(existing_map[raw_id])

    for pk, item in existing_map.items():
        if pk not in seen:
            ordered_items.append(item)

    to_update: list[DictItem] = []
    for idx, item in enumerate(ordered_items, start=1):
        new_order = idx * 10
        if item.sort_order != new_order:
            item.sort_order = new_order
            to_update.append(item)

    if to_update:
        DictItem.objects.bulk_update(to_update, ["sort_order"])
        dict_code = dict_type.code
        transaction.on_commit(lambda: invalidate_dict_cache(dict_code))
        after_order = [item.value for item in ordered_items]
        record_audit(
            actor=actor,
            action="dict_item.reorder",
            target=dict_type,
            changes={"item_order": {"old": before_order, "new": after_order}},
        )

    return len(to_update)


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
    redact = {"raw_value"} if obj.is_secret else ()
    record_audit(
        actor=actor,
        action="setting.create",
        target=obj,
        changes=build_changes_diff(
            {},
            {
                "key": obj.key,
                "value_type": obj.value_type,
                "raw_value": obj.raw_value,
                "is_secret": obj.is_secret,
                "description": obj.description,
            },
            redact_fields=redact,
        ),
        redact_fields=redact,
    )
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
    """Update a setting; preserve secret when omitted and redact secret in AuditLog."""
    was_secret = setting_obj.is_secret
    before = {
        "value_type": setting_obj.value_type,
        "raw_value": setting_obj.raw_value,
        "is_secret": setting_obj.is_secret,
        "description": setting_obj.description,
    }

    setting_obj.value_type = value_type
    setting_obj.is_secret = is_secret
    setting_obj.description = description.strip()

    if raw_value is not None and (not setting_obj.is_secret or raw_value != ""):
        setting_obj.raw_value = raw_value

    setting_obj.full_clean()
    setting_obj.save()

    after = {
        "value_type": setting_obj.value_type,
        "raw_value": setting_obj.raw_value,
        "is_secret": setting_obj.is_secret,
        "description": setting_obj.description,
    }
    setting_key = setting_obj.key
    transaction.on_commit(lambda: invalidate_setting_cache(setting_key))

    redact = {"raw_value"} if (was_secret or setting_obj.is_secret) else ()
    record_audit(
        actor=actor,
        action="setting.update",
        target=setting_obj,
        changes=build_changes_diff(before, after, redact_fields=redact),
        redact_fields=redact,
    )
    return setting_obj


@transaction.atomic
def delete_system_setting(*, actor: User, setting_obj: SystemSetting) -> None:
    setting_key = setting_obj.key
    obj_id = str(setting_obj.pk)
    obj_repr = str(setting_obj)
    redact = {"raw_value"} if setting_obj.is_secret else ()
    before = {
        "key": setting_obj.key,
        "value_type": setting_obj.value_type,
        "raw_value": setting_obj.raw_value,
        "is_secret": setting_obj.is_secret,
    }
    setting_obj.delete()
    transaction.on_commit(lambda: invalidate_setting_cache(setting_key))
    record_audit(
        actor=actor,
        action="setting.delete",
        target_model="sysconfig.systemsetting",
        target_id=obj_id,
        target_repr=obj_repr,
        changes=build_changes_diff(before, {}, redact_fields=redact),
        redact_fields=redact,
    )
