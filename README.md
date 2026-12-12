# Church Care and Leadership Follow-Up System

A Django/OOP web application for coordinating church care, leadership follow-up and oversight reporting.

## Quick start

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in with `admin` / `ChurchCare2026!`.

## Features

- Hierarchical organisational units and concurrent role assignments
- Care case creation, assignment, status workflows and action timelines
- Overdue-case escalation
- Dashboard coverage metrics and category chart
- Audit events and notification log
- Django authentication and admin interface
- Synthetic demo data for local testing

## OOP design

- `TimeStampedModel` is an abstract Django model base class.
- `CaseService` centralises transactional case and action workflows.
- `NotificationChannel` is an abstract interface implemented by in-app and email channels.
- `EscalationService` and `ReportingService` separate policy and reporting responsibilities.

Run tests: `python manage.py test care`
