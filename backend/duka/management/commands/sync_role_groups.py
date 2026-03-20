from django.core.management.base import BaseCommand

from duka.auth import backfill_user_role_groups, ensure_groups_and_permissions


class Command(BaseCommand):
    help = "Sync role-based groups and permissions, then backfill all users."

    def handle(self, *args, **options):
        ensure_groups_and_permissions()
        count = backfill_user_role_groups()
        self.stdout.write(self.style.SUCCESS(f"Synced groups/permissions and backfilled {count} users."))
