from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    # The access rules look these groups up by name. Creating them after every
    # migrate (rather than in a data migration) means a fresh database always has
    # them, even if the migrations are squashed or regenerated.
    from django.contrib.auth.models import Group

    from .access import MANAGER_GROUP, SALES_GROUP

    for name in (MANAGER_GROUP, SALES_GROUP):
        Group.objects.get_or_create(name=name)


class CoreConfig(AppConfig):
    name = "core"

    def ready(self):
        from . import signals  # noqa: F401  (connects cache invalidation handlers)

        post_migrate.connect(create_role_groups, sender=self)
