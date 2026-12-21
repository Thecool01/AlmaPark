# AlmaPark — repository instructions

This is a two-person academic Django project. Read README.md, docs/SRS.md and docs/SDD.md before making a feature change.

- Preserve a modular Django monolith; do not introduce new frameworks unnecessarily.
- Keep scopes small; do not implement future features without asking.
- Work in the relevant app and keep templates/static assets organised.
- Use Django ORM, validation, CSRF-protected POST actions, permission checks and transactions for reservation/status-changing operations.
- Physical occupancy and booking availability are separate. Only active, unexpired bookings block a free spot.
- Public signup always creates a Driver. Operators must only manage their assigned facilities. Verify authorization in views and APIs.
- Seed locations are real Almaty places; spot counts, prices and occupancy are demo values and must be labelled as simulated. Never present them as real-time city data.
- Use Django i18n; new UI strings must be translatable. Kazakh language code is kk.
- Commit schema migrations, not local databases. Never commit real credentials.
- Run python manage.py check, python manage.py makemigrations --check --dry-run, and python manage.py test before completing a feature. Add focused tests.
- Update backlog and docs truthfully; never claim features/testing that have not occurred.
