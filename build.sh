#!/usr/bin/env bash
set -euo pipefail

# The public demo must not accidentally use an ephemeral local SQLite database.
: "${DATABASE_URL:?Set DATABASE_URL to the Render Postgres internal URL}"
: "${DJANGO_SECRET_KEY:?Set a unique Django secret key}"
if [[ "${DJANGO_DEBUG:-}" != "0" ]]; then
    echo "Set DJANGO_DEBUG=0 in the Render environment." >&2
    exit 1
fi

python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput

# Seed only a fresh demo database, and only if explicitly enabled.
if [[ "${ALMAPARK_SEED_DEMO:-0}" == "1" ]]; then
    python manage.py shell -c "from apps.parkings.models import Parking; from django.core.management import call_command; call_command('seed_demo') if not Parking.objects.exists() else print('Demo data already present; skipping seed.')"
fi
