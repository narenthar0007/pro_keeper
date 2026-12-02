"""Auto punch in/out for the Acme HRMS demo company (PythonAnywhere demos)."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.core.cache import cache
from django.utils import timezone

from hrms.models import Attendance, Employee
from hrms.services.attendance import punch

ACME_DEMO_OWNER_USERNAME = 'acme_hrms_owner'

# Local time: catch-up punch in from 06:00; punch out from 17:00 onward.
PUNCH_IN_FROM_HOUR = 6
PUNCH_OUT_FROM_HOUR = 17


def demo_punchable_employees(owner: User):
    return Employee.objects.filter(
        owner=owner,
        user__isnull=False,
        approval_status=Employee.APPROVAL_APPROVED,
        status=Employee.STATUS_ACTIVE,
        is_not_working=False,
    ).select_related('user', 'default_site')


def run_acme_demo_punch(
    owner_username: str = ACME_DEMO_OWNER_USERNAME,
    *,
    phase: str = 'in',
) -> dict:
    """Punch in or out for all demo employees. Returns counts for logging."""
    owner = User.objects.filter(username=owner_username).first()
    if owner is None:
        return {'ok': 0, 'skipped': 0, 'errors': [], 'employees': 0, 'ran': False}

    employees = demo_punchable_employees(owner)
    phases = ['in', 'out'] if phase == 'both' else [phase]
    ok = 0
    skipped = 0
    errors: list[str] = []

    for emp in employees:
        user = emp.user
        lat = emp.latitude or 12.97
        lng = emp.longitude or 77.59
        site = emp.default_site
        for punch_phase in phases:
            try:
                punch(
                    user=user,
                    punch_type=punch_phase,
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

    return {
        'ok': ok,
        'skipped': skipped,
        'errors': errors,
        'employees': employees.count(),
        'ran': True,
    }


def _attendance_stats(owner: User, today):
    employees = demo_punchable_employees(owner)
    total = employees.count()
    if total == 0:
        return None
    emp_ids = employees.values_list('pk', flat=True)
    rows = Attendance.objects.filter(employee_id__in=emp_ids, date=today)
    punched_in = rows.filter(punch_in__isnull=False).count()
    need_out = rows.filter(punch_in__isnull=False, punch_out__isnull=True).exists()
    return {
        'total': total,
        'punched_in': punched_in,
        'need_out': need_out,
    }


def maybe_run_acme_demo_auto_punch() -> dict | None:
    """
    Idempotent daily demo punches. Safe to call on web traffic (middleware).

    - Punch in once per day after 06:00 local if any demo worker is missing punch-in.
    - Punch out once per day after 17:00 local if any worker is still clocked in.
    """
    owner = User.objects.filter(username=ACME_DEMO_OWNER_USERNAME).only('pk', 'username').first()
    if owner is None:
        return None

    now = timezone.localtime()
    today = now.date()
    if now.hour < PUNCH_IN_FROM_HOUR:
        return None

    stats = _attendance_stats(owner, today)
    if stats is None:
        return None

    if now.hour >= PUNCH_OUT_FROM_HOUR:
        if not stats['need_out']:
            return None
        cache_key = f'acme_demo_auto_out:{today}'
        if not cache.add(cache_key, 1, timeout=60 * 60 * 36):
            return None
        return run_acme_demo_punch(phase='out')

    if stats['punched_in'] >= stats['total']:
        return None
    cache_key = f'acme_demo_auto_in:{today}'
    if not cache.add(cache_key, 1, timeout=60 * 60 * 36):
        return None
    return run_acme_demo_punch(phase='in')