"""Token API for HRMS daily expenses from the Expo app (camera / gallery GST bills)."""

from decimal import Decimal, InvalidOperation

from django.db import IntegrityError
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    parser_classes,
    permission_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.brand_scoping import get_request_brand
from accounts.models import UserProfile
from accounts.privileges import get_user_role, has_privilege
from hrms.models import DailyExpense, DailyExpenseLine, Employee
from hrms.services.scoping import (
    daily_expenses_for_user,
    employees_for_user,
    get_owner_for_user,
    sites_for_user,
    user_can_access_hrms,
)

AUTH = [TokenAuthentication, SessionAuthentication]


def _deny_hrms():
    return Response({'detail': 'HRMS not enabled.'}, status=status.HTTP_403_FORBIDDEN)


def _deny_privilege():
    return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)


def _require_hrms_daily_expense(request):
    if not user_can_access_hrms(request.user):
        return _deny_hrms()
    if not has_privilege(request.user, 'hrms_daily_expenses'):
        return _deny_privilege()
    return None


def _decimal_field(raw, default=None):
    if raw is None or raw == '':
        return default
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return default


def _line_payload(request, line):
    bill_url = ''
    if line.gst_bill_file:
        try:
            bill_url = request.build_absolute_uri(line.gst_bill_file.url)
        except ValueError:
            bill_url = ''
    return {
        'id': line.id,
        'category': line.category,
        'category_label': line.get_category_display(),
        'item_name': line.item_name,
        'quantity': str(line.quantity),
        'unit': line.unit,
        'amount': str(line.amount),
        'remark': line.remark,
        'has_gst_bill': line.has_gst_bill,
        'gst_bill_number': line.gst_bill_number,
        'vendor_name': line.vendor_name,
        'vendor_gstin': line.vendor_gstin,
        'taxable_amount': str(line.taxable_amount) if line.taxable_amount is not None else '',
        'gst_rate': str(line.gst_rate) if line.gst_rate is not None else '',
        'gst_amount': str(line.gst_amount) if line.gst_amount is not None else '',
        'gst_bill_url': bill_url,
    }


def _expense_payload(request, expense):
    lines = [_line_payload(request, line) for line in expense.lines.all()]
    total = sum((line.amount for line in expense.lines.all()), Decimal('0'))
    return {
        'id': expense.id,
        'date': expense.date.isoformat(),
        'site_id': expense.site_id,
        'site_name': expense.site.name,
        'employee_id': expense.employee_id,
        'employee_name': expense.employee.name,
        'employee_code': expense.employee.emp_code,
        'notes': expense.notes,
        'total_amount': str(total),
        'lines': lines,
    }


def _resolve_employee(request, employee_id):
    emps = employees_for_user(request.user, request).filter(
        approval_status=Employee.APPROVAL_APPROVED,
        status=Employee.STATUS_ACTIVE,
    )
    role = get_user_role(request.user)
    if role == UserProfile.ROLE_EMPLOYEE:
        row = getattr(request.user, 'hrms_employee', None)
        if row is None:
            return None, Response({'detail': 'No employee profile linked.'}, status=400)
        return row, None
    if employee_id:
        return emps.filter(pk=employee_id).first(), None
    return None, Response({'detail': 'employee_id is required.'}, status=400)


@api_view(['GET'])
@authentication_classes(AUTH)
@permission_classes([IsAuthenticated])
def mobile_hrms_expense_meta(request):
    denied = _require_hrms_daily_expense(request)
    if denied:
        return denied
    role = get_user_role(request.user)
    sites = sites_for_user(request.user, request)
    emps = employees_for_user(request.user, request).filter(
        approval_status=Employee.APPROVAL_APPROVED,
        status=Employee.STATUS_ACTIVE,
    )
    my_employee = None
    emp_row = getattr(request.user, 'hrms_employee', None)
    if emp_row is not None:
        my_employee = {
            'id': emp_row.pk,
            'name': emp_row.name,
            'emp_code': emp_row.emp_code,
            'default_site_id': emp_row.default_site_id,
        }
    return Response(
        {
            'sites': [{'id': s.id, 'name': s.name} for s in sites],
            'employees': [
                {'id': e.id, 'name': e.name, 'emp_code': e.emp_code, 'default_site_id': e.default_site_id}
                for e in emps[:300]
            ],
            'categories': [
                {'value': value, 'label': label} for value, label in DailyExpenseLine.CATEGORY_CHOICES
            ],
            'my_employee': my_employee,
            'role': role,
        }
    )


@api_view(['GET'])
@authentication_classes(AUTH)
@permission_classes([IsAuthenticated])
def mobile_hrms_daily_expenses(request):
    denied = _require_hrms_daily_expense(request)
    if denied:
        return denied
    qs = daily_expenses_for_user(request.user, request).order_by('-date', '-id')[:80]
    return Response([_expense_payload(request, row) for row in qs])


@api_view(['POST'])
@authentication_classes(AUTH)
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def mobile_hrms_daily_expense_submit(request):
    """Create or append a daily expense line; upload GST bill photo via multipart field gst_bill_file."""
    denied = _require_hrms_daily_expense(request)
    if denied:
        return denied

    data = request.data
    employee, err = _resolve_employee(request, data.get('employee_id'))
    if err:
        return err
    if employee is None:
        return Response({'detail': 'Employee not found or not allowed.'}, status=400)

    site_id = data.get('site_id')
    site = sites_for_user(request.user, request).filter(pk=site_id).first()
    if site is None:
        return Response({'detail': 'Site not found or not allowed.'}, status=400)

    expense_date = parse_date(str(data.get('date') or '')) or timezone.localdate()

    item_name = (data.get('item_name') or '').strip()
    if not item_name:
        return Response({'detail': 'item_name is required.'}, status=400)
    amount = _decimal_field(data.get('amount'))
    if amount is None or amount <= 0:
        return Response({'detail': 'amount must be greater than zero.'}, status=400)

    role = get_user_role(request.user)
    owner = request.user if role == UserProfile.ROLE_OWNER else get_owner_for_user(request.user)
    brand = get_request_brand(request)

    expense_id = data.get('expense_id')
    if expense_id:
        expense = daily_expenses_for_user(request.user, request).filter(pk=expense_id).first()
        if expense is None:
            return Response({'detail': 'Expense entry not found.'}, status=404)
    else:
        expense = DailyExpense.objects.filter(
            employee=employee,
            site=site,
            date=expense_date,
        ).first()
        if expense is None:
            expense = DailyExpense(
                owner=owner or employee.owner,
                brand=brand,
                employee=employee,
                site=site,
                date=expense_date,
                notes=(data.get('notes') or '').strip(),
                recorded_by=request.user,
            )
            try:
                expense.save()
            except IntegrityError:
                expense = DailyExpense.objects.filter(
                    employee=employee,
                    site=site,
                    date=expense_date,
                ).first()

    has_gst = str(data.get('has_gst_bill', '')).lower() in ('1', 'true', 'yes', 'on')
    gst_bill_number = (data.get('gst_bill_number') or '').strip()
    bill_file = request.FILES.get('gst_bill_file')
    if has_gst and not gst_bill_number and not bill_file:
        return Response(
            {'detail': 'GST bill number or gst_bill_file photo is required when has_gst_bill is true.'},
            status=400,
        )

    taxable = _decimal_field(data.get('taxable_amount'))
    gst_rate = _decimal_field(data.get('gst_rate'))
    gst_amount = _decimal_field(data.get('gst_amount'))
    if gst_amount is None and taxable is not None and gst_rate is not None:
        gst_amount = (taxable * gst_rate / Decimal('100')).quantize(Decimal('0.01'))

    cat = (data.get('category') or DailyExpenseLine.CAT_OTHER).strip()
    valid_categories = {choice[0] for choice in DailyExpenseLine.CATEGORY_CHOICES}
    if cat not in valid_categories:
        cat = DailyExpenseLine.CAT_OTHER
    line = DailyExpenseLine(
        expense=expense,
        category=cat,
        item_name=item_name,
        quantity=_decimal_field(data.get('quantity'), Decimal('1')) or Decimal('1'),
        unit=(data.get('unit') or '').strip(),
        amount=amount,
        remark=(data.get('remark') or '').strip(),
        has_gst_bill=has_gst,
        gst_bill_number=gst_bill_number,
        vendor_name=(data.get('vendor_name') or '').strip(),
        vendor_gstin=(data.get('vendor_gstin') or '').strip().upper(),
        taxable_amount=taxable,
        gst_rate=gst_rate,
        gst_amount=gst_amount,
    )
    if bill_file:
        line.gst_bill_file = bill_file
    line.save()

    return Response(_expense_payload(request, expense), status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes(AUTH)
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def mobile_hrms_daily_expense_line_gst_bill(request, line_id):
    """Upload or replace GST bill photo for an existing line."""
    denied = _require_hrms_daily_expense(request)
    if denied:
        return denied
    bill_file = request.FILES.get('gst_bill_file')
    if not bill_file:
        return Response({'detail': 'gst_bill_file is required.'}, status=400)
    line = (
        DailyExpenseLine.objects.select_related('expense')
        .filter(
            pk=line_id,
            expense_id__in=daily_expenses_for_user(request.user, request).values('pk'),
        )
        .first()
    )
    if line is None:
        return Response({'detail': 'Line not found.'}, status=404)
    line.gst_bill_file = bill_file
    line.has_gst_bill = True
    line.save(update_fields=['gst_bill_file', 'has_gst_bill'])
    return Response(_line_payload(request, line))