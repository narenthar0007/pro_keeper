-- Run on PythonAnywhere ONLY if you cannot use: python manage.py sync_default_privileges
-- SQLite: open with  sqlite3 /home/YOURUSERNAME/pro_keeper/db.sqlite3 < deploy/sync_new_privileges.sql
-- Prefer the Django command (handles all DEFAULT_PRIVILEGES rows).

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'owner', 'hrms_daily_expenses', 'View and export daily site expenses', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='owner' AND code='hrms_daily_expenses');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'owner', 'hrms_site_updates', 'Post site updates', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='owner' AND code='hrms_site_updates');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'owner', 'appointments_manage', 'Manage appointments & public booking', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='owner' AND code='appointments_manage');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'manager', 'hrms_daily_expenses', 'Record daily site expenses', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='manager' AND code='hrms_daily_expenses');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'manager', 'appointments_manage', 'Manage appointments & public booking', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='manager' AND code='appointments_manage');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'employee', 'hrms_daily_expenses', 'Record own daily expenses', 1, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='employee' AND code='hrms_daily_expenses');

INSERT INTO accounts_roleprivilege (role, code, label, enabled, description)
SELECT 'employee', 'appointments_manage', 'Manage appointments & public booking', 0, ''
WHERE NOT EXISTS (SELECT 1 FROM accounts_roleprivilege WHERE role='employee' AND code='appointments_manage');