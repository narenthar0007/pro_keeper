# Acme demo company — PythonAnywhere only

Creates **1 owner**, **2 managers**, **10 employees**, **20 construction sites**, HRMS enabled, appointment availability, and a **daily punch job**.

**Do not run the seed on your local PC** unless you want test data in local `db.sqlite3`.

---

## 1. Pull latest code

```bash
cd ~/pro_keeper
workon prokeeper
git pull origin main
pip install -r requirements-pythonanywhere.txt
python manage.py migrate
python manage.py collectstatic --no-input
```

**Web** → **Reload**.

---

## 2. Sync privileges (appointments + daily expenses + HRMS)

**Recommended:**

```bash
python manage.py sync_default_privileges
```

**Or raw SQL** (if Django command unavailable):

```bash
cd ~/pro_keeper
sqlite3 db.sqlite3 < deploy/sync_new_privileges.sql
```

---

## 3. Create the dummy company (one time)

```bash
python manage.py seed_acme_hrms_demo
```

To remove later:

```bash
python manage.py seed_acme_hrms_demo --clear
```

### Logins printed by the command

| Role | Username | Password |
|------|----------|----------|
| Owner | `acme_hrms_owner` | `AcmeDemo@2025` |
| Manager | `acme_mgr01` | `Mgr@2025` |
| Manager | `acme_mgr02` | `Mgr@2025` |
| Employee | `acme_e01` … `acme_e10` | Last **4 digits** of mobile (e.g. `2001` for worker 1) |

Sites appear as **ACME_DEMO Project 01** … **20** under HRMS → Sites.

---

## 4. Daily punch in/out (all 10 employees + 2 managers)

Managers and employees with logins can punch manually from **HRMS → Punch**. To **simulate** everyone automatically:

**Morning punch in** (schedule ~09:05 IST):

```bash
cd ~/pro_keeper && workon prokeeper && python manage.py simulate_acme_daily_punch --phase=in
```

**Evening punch out** (schedule ~18:05 IST):

```bash
cd ~/pro_keeper && workon prokeeper && python manage.py simulate_acme_daily_punch --phase=out
```

### PythonAnywhere scheduled tasks

**Dashboard** → **Tasks** → add two **daily** tasks (times are **UTC** on PythonAnywhere):

| When (IST) | UTC (approx) | Command |
|------------|--------------|---------|
| 09:05 | 03:35 | `python3.12 /home/YOURUSERNAME/.virtualenvs/prokeeper/bin/python /home/YOURUSERNAME/pro_keeper/manage.py simulate_acme_daily_punch --phase=in` |
| 18:05 | 12:35 | `python3.12 /home/YOURUSERNAME/.virtualenvs/prokeeper/bin/python /home/YOURUSERNAME/pro_keeper/manage.py simulate_acme_daily_punch --phase=out` |

Replace `YOURUSERNAME` and Python path with your account paths (same as WSGI virtualenv).

---

## 5. Verify

- Login as `acme_hrms_owner` → **HRMS** → Workforce (12 people), Sites (20), Attendance after cron runs.
- **Appointments** → `/appointments/` (owner has `appointments_manage` + availability Mon–Fri 9–17).
- **Daily expenses** → `/hrms/expenses/` (`hrms_daily_expenses` privilege).

---

## Why not pure SQL for the whole company?

Passwords must be hashed (Django `pbkdf2_sha256`). Use `seed_acme_hrms_demo` on the server — do not paste raw `INSERT INTO auth_user` unless you pre-generate hashes.

Privilege-only updates are safe in `deploy/sync_new_privileges.sql`.