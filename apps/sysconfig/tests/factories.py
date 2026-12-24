"""Reusable factory-boy factories for apps.sysconfig."""

import factory

from apps.sysconfig.models import BadgeStyle, DictItem, DictType, SystemSetting


class DictTypeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = DictType

    code = factory.Sequence(lambda n: f"dict_{n}")
    name = factory.Sequence(lambda n: f"字典{n}")
    description = "测试数据字典"
    is_active = True


class DictItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = DictItem

    dict_type = factory.SubFactory(DictTypeFactory)
    value = factory.Sequence(lambda n: f"val_{n}")
    label = factory.Sequence(lambda n: f"标签{n}")
    badge_style = BadgeStyle.INFO
    sort_order = factory.Sequence(lambda n: n * 10)
    is_active = True


class SystemSettingFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SystemSetting

    key = factory.Sequence(lambda n: f"app.setting_{n}")
    value_type = SystemSetting.ValueType.STR
    raw_value = "default-value"
    is_secret = False
    description = "测试系统配置"
