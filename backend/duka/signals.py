from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

from .auth import ensure_groups_and_permissions, sync_user_role_group
from .models import User


@receiver(post_migrate)
def setup_role_groups(sender, **kwargs):
    """
    Keep group and permission mapping present after migrations.
    """

    if sender.name != "duka":
        return
    ensure_groups_and_permissions()


@receiver(post_save, sender=User)
def sync_user_group_on_save(sender, instance, **kwargs):
    """
    Keep managed group membership aligned with role on create/edit.
    """

    ensure_groups_and_permissions()
    sync_user_role_group(instance)
