# Church Care and Leadership Follow-Up System

A Django/OOP web application for coordinating church care, leadership follow-up and oversight reporting.

## Quick start

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in with the local demo account `admin` / `ChurchCare2026!`.
The demo command creates synthetic accounts. For screenshots, use a fresh local development
database and never use real member information. The demo command resets the passwords for
its demo usernames, so do not run it against a production database.

Other seeded accounts use `Care2026!`:

- `caregiver1` is a Disciple Maker for Demo Disciple Group 1.
- `caregiver2` has Disciple Maker and MC Shepherd assignments.
- `districtzonal` has both District Pastor and Zonal Pastor assignments.
- `sectorlead` is a Sector Shepherd.
- `member1` through `member4` are synthetic members.

## Evidence screens

- `/admin/` manages demo accounts, units, roles, cases, status history and escalations.
- `/units/` displays the accessible organisation hierarchy.
- `/reports/` filters coverage by date range and accessible unit.
- `/notifications/` displays notification log entries.
- `/cases/` lists only cases within the signed-in user's unit scope.
- `/cases/<id>/` shows assignment reasons, care actions, status changes and escalation records.

Users see cases in units assigned to their active roles and descendant units. Direct case URLs
are checked against the same scope and return HTTP 403 when access is denied. Case statuses
are changed through `CaseService`, which rejects invalid transitions and writes actor history.

Run overdue escalation from a scheduler using:

```powershell
python manage.py escalate_overdue
```

Each overdue case is recorded as moving up one unit level. If an active next-level role holder is
available, ownership is reassigned and an in-app notification is logged. Email is not sent by
the current demo implementation.

## Features

- Hierarchical organisational units and concurrent role assignments
- Role- and unit-scoped dashboards and direct-URL access checks
- Care case assignment reasons, status history and action timelines
- One-level overdue escalation, reassignment and notification logs
- Filterable coverage reporting, including overdue actions and unallocated carers
- Dashboard category chart with an accessible table alternative
- Audit events and notification log
- Django authentication and admin interface
- Synthetic demo data for local testing

## OOP design

- `TimeStampedModel` is an abstract Django model base class.
- `CaseService` centralises transactional case and action workflows.
- `NotificationChannel` is an abstract interface implemented by in-app and email channels.
- `EscalationService` and `ReportingService` separate policy and reporting responsibilities.

Run tests: `python manage.py test care`
