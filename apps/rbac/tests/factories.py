"""Reusable factory-boy factories for apps.rbac."""

import factory

from apps.rbac.models import Role


class RoleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Role

    code = factory.Sequence(lambda n: f"role-{n}")
    name = factory.Sequence(lambda n: f"角色{n}")
    description = "测试角色"
    is_active = True
    is_builtin = False
