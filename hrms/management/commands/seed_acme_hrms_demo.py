"""
Demo construction company for PythonAnywhere ONLY (do not run on local if you avoid test data).

Creates: 1 owner, 2 managers, 10 employees, 20 sites (projects), HRMS enabled, appointment settings.

Usage (Bash on PythonAnywhere):
    python manage.py sync_default_privileges
    python manage.py seed_acme_hrms_demo
    python manage.py seed_acme_hrms_demo --clear
"""

from __future__ import annotations

from datetime import time
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.brands import ensure_default_brands
from accounts.models import Brand, UserProfile, ensure_default_privileges
from appointments.models import AppointmentAvailability, AppointmentSettings
from hrms.models import Employee, OwnerHrmsSettings, Site, SiteAssignment
from hrms.services.attendance import approve_employee
from hrms.services.scoping import get_or_create_owner_settings
from hrms.services.users import ensure_employee_login

OWNER_USERNAME = 'acme_hrms_owner'
OWNER_PASSWORD = 'AcmeDemo@2025'
COMPANY_TAG = 'ACME_DEMO'

MANAGER_SPECS = [
    {'emp_code': 'ACME-MGR01', 'name': 'Arjun Manager', 'mobile': '9100000101', 'username': 'acme_mgr01'},
    {'emp_code': 'ACME-MGR02', 'name': 'Bina Manager', 'mobile': '9100000102', 'username': 'acme_mgr02'},
]
MANAGER_PASSWORD = 'Mgr@2025'

EMPLOYEE_SPECS = [
    {'emp_code': f'ACME-E{i:02d}', 'name': f'Worker {i}', 'mobile': f'91000002{i:02d}'}
    for i in range(1, 11)
]
EMPLOYEE_PASSWORD_SUFFIX = 'last4'  # password = last 4 digits of mobile


class Command(BaseCommand):
    help = 'Seed Acme demo HRMS company (20 sites, 10 staff, 2 managers) — intended for PythonAnywhere'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Remove acme_* users and all HRMS rows owned by acme_hrms_owner',
        )
        parser.add_argument(
            '--owner-username',
            default=OWNER_USERNAME,
            help='Owner login username (default: acme_hrms_owner)',
        )

    def handle(self, *args, **options):
        ensure_default_privileges()
        ensure_default_brands()
        brand = Brand.objects.filter(is_default=True).first() or Brand.objects.first()
        owner_username = options['owner_username']

        if options['clear']:
            self._clear(owner_username)
            return

        with transaction.atomic():
            owner = self._ensure_owner(owner_username, brand)
            settings_row = get_or_create_owner_settings(owner, brand=brand)
            settings_row.hrms_enabled = True
            settings_row.is_paid = True
            settings_row.industry = OwnerHrmsSettings.INDUSTRY_CONSTRUCTION
            settings_row.whatsapp_number = '9876543210'
            settings_row.save()

            sites = self._ensure_sites(owner, brand)
            managers = self._ensure_managers(owner, brand, sites)
            self._ensure_employees(owner, brand, sites)
            self._assign_managers(sites, managers)
            self._ensure_appointments(owner)

        self.stdout.write(self.style.SUCCESS('Acme HRMS demo company created.'))
        self._print_logins(owner_username)

    def _clear(self, owner_username):
        owner = User.objects.filter(username=owner_username).first()
        if owner:
            Employee.objects.filter(owner=owner).delete()
            Site.objects.filter(owner=owner).delete()
            OwnerHrmsSettings.objects.filter(owner=owner).delete()
            AppointmentSettings.objects.filter(host=owner).delete()
            AppointmentAvailability.objects.filter(host=owner).delete()
            owner.delete()
        User.objects.filter(username__startswith='acme_').delete()
        self.stdout.write(self.style.WARNING('Cleared Acme demo users and HRMS data.'))

    def _ensure_owner(self, username, brand):
        user, created = User.objects.get_or_create(username=username, defaults={'email': 'owner@acme-demo.test'})
        if created or not user.check_password(OWNER_PASSWORD):
            user.set_password(OWNER_PASSWORD)
            user.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = UserProfile.ROLE_OWNER
        profile.brand = brand
        profile.can_manage_appointments = True
        profile.save()
        return user

    def _ensure_sites(self, owner, brand):
        sites = []
        for n in range(1, 21):
            name = f'{COMPANY_TAG} Project {n:02d}'
            site, _ = Site.objects.get_or_create(
                owner=owner,
                name=name,
                defaults={
                    'brand': brand,
                    'site_type': Site.TYPE_CONSTRUCTION,
                    'address': f'Site {n}, Demo Industrial Area',
                    'status': Site.STATUS_ACTIVE,
                    'created_by': owner,
                    'latitude': Decimal('12.9716000') + Decimal(n) * Decimal('0.001'),
                    'longitude': Decimal('77.5946000') + Decimal(n) * Decimal('0.001'),
                },
            )
            sites.append(site)
        return sites

    def _ensure_managers(self, owner, brand, sites):
        managers = []
        for idx, spec in enumerate(MANAGER_SPECS):
            emp, _ = Employee.objects.update_or_create(
                owner=owner,
                emp_code=spec['emp_code'],
                defaults={
                    'brand': brand,
                    'name': spec['name'],
                    'mobile': spec['mobile'],
                    'job_role': 'Site Manager',
                    'company_name': 'Acme Construction Demo',
                    'status': Employee.STATUS_ACTIVE,
                    'approval_status': Employee.APPROVAL_APPROVED,
                    'latitude': Decimal('12.9720000'),
                    'longitude': Decimal('77.5950000'),
                    'default_site': sites[idx * 10] if sites else None,
                    'created_by': owner,
                },
            )
            user = ensure_employee_login(
                emp,
                role=UserProfile.ROLE_MANAGER,
                brand=brand,
                username=spec['username'],
                password=MANAGER_PASSWORD,
                created_by=owner,
            )
            profile = user.profile
            profile.can_manage_appointments = True
            profile.save(update_fields=['can_manage_appointments', 'role', 'brand'])
            managers.append(user)
        return managers

    def _ensure_employees(self, owner, brand, sites):
        for i, spec in enumerate(EMPLOYEE_SPECS):
            site = sites[i % len(sites)]
            emp, _ = Employee.objects.update_or_create(
                owner=owner,
                emp_code=spec['emp_code'],
                defaults={
                    'brand': brand,
                    'name': spec['name'],
                    'mobile': spec['mobile'],
                    'job_role': 'Site Worker',
                    'company_name': 'Acme Construction Demo',
                    'status': Employee.STATUS_ACTIVE,
                    'approval_status': Employee.APPROVAL_PENDING,
                    'latitude': site.latitude,
                    'longitude': site.longitude,
                    'default_site': site,
                    'created_by': owner,
                },
            )
            pwd = spec['mobile'][-4:]
            login_name = spec['emp_code'].lower().replace('-', '_')
            ensure_employee_login(
                emp,
                role=UserProfile.ROLE_EMPLOYEE,
                brand=brand,
                username=login_name,
                password=pwd,
                created_by=owner,
            )
            approve_employee(actor=owner, employee=emp, approve=True)

    def _assign_managers(self, sites, manager_users):
        mid = len(sites) // 2
        for site in sites[:mid]:
            SiteAssignment.objects.get_or_create(site=site, manager=manager_users[0])
        for site in sites[mid:]:
            SiteAssignment.objects.get_or_create(site=site, manager=manager_users[1])

    def _ensure_appointments(self, owner):
        AppointmentSettings.objects.get_or_create(
            host=owner,
            defaults={
                'slot_duration_minutes': 30,
                'public_display_name': 'Acme Construction',
                'public_designation': 'Site visits',
                'timezone_name': 'Asia/Kolkata',
            },
        )
        for day in range(1, 6):
            AppointmentAvailability.objects.get_or_create(
                host=owner,
                day_of_week=day,
                start_time=time(9, 0),
                end_time=time(17, 0),
                defaults={'slot_duration_minutes': 30, 'is_active': True},
            )

    def _print_logins(self, owner_username):
        self.stdout.write('')
        self.stdout.write('--- Logins (run ONLY on PythonAnywhere) ---')
        self.stdout.write(f'  Owner     {owner_username} / {OWNER_PASSWORD}')
        self.stdout.write(f'  Manager 1 acme_mgr01 / {MANAGER_PASSWORD}')
        self.stdout.write(f'  Manager 2 acme_mgr02 / {MANAGER_PASSWORD}')
        self.stdout.write('  Employees acme_e01 … acme_e10 / password = last 4 digits of mobile (e.g. 2001 for 9100000201)')
        self.stdout.write('')
        self.stdout.write('Daily punch simulation (schedule on PythonAnywhere):')
        self.stdout.write(f'  python manage.py simulate_acme_daily_punch --owner-username {owner_username} --phase=in')
        self.stdout.write(f'  python manage.py simulate_acme_daily_punch --owner-username {owner_username} --phase=out')