# AlmaPark — Smart Parking Almaty

**Urban Parking Management and Reservation System**  
Basics of Information Systems · KBTU · Final Project

A modular Django web application for discovering and managing parking in Almaty.
The current release is **v0.1.0 (starter)** — not the finished exam project.
All availability, prices and locations in the sample catalogue are synthetic demo data.

## Current state

- Working: Django configuration, SQLite, custom user model, registration, login and logout, profile, demo parking catalogue, parking and district search, spot details, and Django Admin CRUD for the starter models.
- Starter UI: responsive page templates, three-language switch (EN, RU, KK) with editable translation catalogs. Demo records are not translated.
- Planned: interactive map and polling, reservation and expiry logic, operator dashboard, driver status reports, notifications, reviews, favorites, analytics, simulation, and expanded admin access rules.

## Local setup

Requires Python 3.12 (recommended) and Git.

Clone the shared repository (replace the URL with the actual repository URL), or unpack the starter archive:

    git clone https://github.com/Thecool01/AlmaPark.git
    cd AlmaPark
    python -m venv .venv

Activate the virtual environment:

**Windows PowerShell**

    .\.venv\Scripts\Activate.ps1

**macOS/Linux**

    source .venv/bin/activate

Then, on any platform:

    python -m pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed_demo
    python manage.py createsuperuser
    python manage.py runserver

- Website: http://127.0.0.1:8000/
- Catalogue: http://127.0.0.1:8000/parkings/
- Admin: http://127.0.0.1:8000/admin/
- Health endpoint: http://127.0.0.1:8000/health/

Use a locally chosen username and password for the superuser. No real credentials are included.
If activation is restricted on Windows, call .venv\Scripts\python.exe directly instead.
The defaults are for local development only; do not expose the development server to the internet.

## Verify changes

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test

Update translations after editing the .po files:

    python -m pip install -r requirements-dev.txt
    python scripts/compile_translations.py

Commit both .po and .mo files. Commit migrations, not your local db.sqlite3.
See [CONTRIBUTING.md](CONTRIBUTING.md) for branches and pull requests.

## Documentation

- [Requirements / SRS](docs/SRS.md)
- [Architecture / SDD](docs/SDD.md)
- [Exam checklist](docs/EXAM_CHECKLIST.md)
- [Development backlog](docs/BACKLOG.md)
- [Deployment notes](docs/DEPLOYMENT.md)

## Planned scope

The final demo should show a driver finding and reserving a spot, an operator managing a parking facility and an admin managing records. No real payments, cameras, municipal integration, or vehicle plate data are needed for the exam.
