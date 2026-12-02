"""Sync role privileges from DEFAULT_PRIVILEGES (run on PythonAnywhere after git pull)."""

from django.core.management.base import BaseCommand

from accounts.models import RolePrivilege, ensure_default_privileges


class Command(BaseCommand):
    help = 'Insert any missing role privileges (appointments, daily expenses, HRMS, etc.)'

    def handle(self, *args, **options):
        before = RolePrivilege.objects.count()
        ensure_default_privileges()
        after = RolePrivilege.objects.count()
        added = after - before
        self.stdout.write(self.style.SUCCESS(f'Role privileges: {after} rows ({added} new).'))