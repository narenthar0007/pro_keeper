"""
Simulate punch in/out for all approved Acme demo employees.

Auto mode: after seed_acme_hrms_demo, punches run daily via AcmeDemoPunchMiddleware
(first site visit after 06:00 for punch-in, after 17:00 for punch-out).

Manual override:
    python manage.py simulate_acme_daily_punch
    python manage.py simulate_acme_daily_punch --phase=out
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from hrms.services.acme_demo_punch import ACME_DEMO_OWNER_USERNAME, run_acme_demo_punch


class Command(BaseCommand):
    help = 'Punch in or out for all demo company employees linked to a login'

    def add_arguments(self, parser):
        parser.add_argument('--owner-username', default=ACME_DEMO_OWNER_USERNAME)
        parser.add_argument(
            '--phase',
            choices=('in', 'out', 'both'),
            default='both',
            help='Punch phase to run',
        )

    def handle(self, *args, **options):
        result = run_acme_demo_punch(
            options['owner_username'],
            phase=options['phase'],
        )
        if not result['ran']:
            self.stderr.write(
                self.style.ERROR(
                    f'Owner {options["owner_username"]} not found. Run seed_acme_hrms_demo first.'
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f'{timezone.localdate()}: punch OK={result["ok"]}, skipped={result["skipped"]}, '
                f'errors={len(result["errors"])} for {result["employees"]} employees'
            )
        )
        for line in result['errors'][:20]:
            self.stdout.write(self.style.WARNING(line))