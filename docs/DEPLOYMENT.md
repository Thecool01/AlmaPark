# Deployment (Render trial)

This branch prepares a free Render demo using PostgreSQL and Gunicorn. Local SQLite
development remains supported. Deployment has not yet been verified on a live Render instance.

## Dashboard setup

1. Create a free Render Postgres instance. Use the same region for the web service.
2. Create a Python Web Service linked to this repo. Test the deployment branch before merging:
   `deploy/render`. Keep Root Directory empty.
3. Build Command: `bash build.sh`
4. Start Command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1`
5. Choose Free instance. The `.python-version` file selects Python 3.12 (remove any
   conflicting PYTHON_VERSION override).
6. Set environment variables in Render, not GitHub:

   | Key | Value |
   | --- | --- |
   | DATABASE_URL | Internal Database URL from the existing Postgres instance |
   | DJANGO_DEBUG | 0 |
   | DJANGO_SECRET_KEY | Generate a unique random value |
   | ALMAPARK_SEED_DEMO | 1 for initial demo database only |
   | ALMAPARK_DEMO_PASSWORD | Strong, private password for demo-only users |

   The Render hostname is automatically added to allowed hosts and trusted CSRF
   origins. For custom domains set DJANGO_ALLOWED_HOSTS and DJANGO_CSRF_TRUSTED_ORIGINS.
   Never share any real secrets or commit .env. Use only demo data.

7. Deploy. The build script installs packages, runs collectstatic, migrates the
   database and optionally seeds an empty database. Existing parking data is not
   reset automatically on a redeploy; different branches should not share a live
   database unless their migrations are compatible. Set ALMAPARK_SEED_DEMO=0 after
   the initial successful deployment.
8. Check `/health/`, the home page, map, language switching, login, bookings and
   role permissions. Check `python manage.py check --deploy` and review warnings
   where command execution is available. Free Render instances have limitations
   on shell access, persistent storage, and database retention.

## Demo limitations

The seed data contains real locations but simulated occupancy and demo values where
actual counts/prices are unavailable. The simulator is not started automatically.
Do not expose runserver, commit credentials, or rely on the free host for production.
Keep a tested laptop demo and video as backup.

## Local verification

```sh
python -m pip install -r requirements-dev.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```
