"""
Simulate punch in/out for all approved Acme demo employees (cron on PythonAnywhere).

Schedule (Tasks tab, UTC times — adjust for IST):
  03:35 UTC ≈ 09:05 IST  →  --phase=in
  12:35 UTC ≈ 18:05 IST  →  --phase=out

Usage:
    python manage.py simulate_acme_daily_punch
    python manage.py simulate_acme_daily_punch --phase=out
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from hrms.models import Employee
from hrms.services.attendance import punch

DEFAULT_OWNER = 'acme_hrms_owner'


class Command(BaseCommand):
    help = 'Punch in or out for all demo company employees linked to a login'

    def add_arguments(self, parser):
        parser.add_argument('--owner-username', default=DEFAULT_OWNER)
        parser.add_argument(
            '--phase',
            choices=('in', 'out', 'both'),
            default='both',
            help='Punch phase to run',
        )

    def handle(self, *args, **options):
        owner = User.objects.filter(username=options['owner_username']).first()
        if owner is None:
            self.stderr.write(self.style.ERROR(f'Owner {options["owner_username"]} not found. Run seed_acme_hrms_demo first.'))
            return

        employees = Employee.objects.filter(
            owner=owner,
            user__isnull=False,
            approval_status=Employee.APPROVAL_APPROVED,
            status=Employee.STATUS_ACTIVE,
            is_not_working=False,
        ).select_related('user', 'default_site')

        phases = ['in', 'out'] if options['phase'] == 'both' else [options['phase']]
        ok = 0
        skipped = 0
        errors = []

        for emp in employees:
            user = emp.user
            lat = emp.latitude or 12.97
            lng = emp.longitude or 77.59
            site = emp.default_site
            for phase in phases:
                try:
                    punch(
                        user=user,
                        punch_type=phase,
                        lat=lat,
                        lng=lng,
                        site=site,
                        request=None,
                    )
                    ok += 1
                except Exception as exc:
                    msg = str(exc)
                    if 'Already punched' in msg or 'Punch in first' in msg:
                        skipped += 1
                    else:
                        errors.append(f'{emp.emp_code}: {msg}')

        self.stdout.write(
            self.style.SUCCESS(
                f'{timezone.localdate()}: punch OK={ok}, skipped={skipped}, errors={len(errors)} '
                f'for {employees.count()} employees'
            )
        )
        for line in errors[:20]:
            self.stdout.write(self.style.WARNING(line))