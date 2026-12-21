# Deployment: PythonAnywhere (free account)

Result: `https://<username>.pythonanywhere.com`. SQLite database, no paid features.

Free-account limits that matter here (help.pythonanywhere.com/pages/FreeAccountsFeatures):
one web app, which expires after 1 month unless you press "Run until 1 month from today";
no scheduled or always-on tasks for new accounts; 100 CPU-seconds a day for consoles; 512 MiB disk.
Because nothing can run in the background, the occupancy simulator runs inside requests
(`ALMAPARK_LIVE_SIMULATION_SECONDS`, see below).

## 1. Code and virtualenv (Bash console)

```bash
git clone https://github.com/Thecool01/AlmaPark.git
cd AlmaPark
mkvirtualenv --python=/usr/bin/python3.12 almapark   # the env is activated afterwards
pip install -r requirements.txt
```

## 2. Settings file `~/AlmaPark/.env` (not in git)

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"   # copy the output
nano .env
```

```
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<the long random value>
DJANGO_ALLOWED_HOSTS=<username>.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://<username>.pythonanywhere.com
DJANGO_SECURE_SSL_REDIRECT=0
DJANGO_HSTS_SECONDS=3600
ALMAPARK_DEMO_PASSWORD=<a strong password for the demo accounts>
ALMAPARK_LIVE_SIMULATION_SECONDS=15
```

`config/settings.py` reads this file automatically. HTTPS redirect is done by PythonAnywhere
("Force HTTPS" in step 4), so Django's own redirect is off.

## 3. Database, demo data, static files

```bash
python scripts/compile_translations.py
python manage.py migrate
python manage.py seed_demo
python manage.py collectstatic --noinput
python manage.py check --deploy
```

## 4. Web tab

1. Add a new web app → **Manual configuration** → Python 3.12.
2. **Virtualenv**: `/home/<username>/.virtualenvs/almapark`
3. **Source code** and **Working directory**: `/home/<username>/AlmaPark`
4. **WSGI configuration file** (link on the Web tab): replace everything with:

   ```python
   import os
   import sys

   path = "/home/<username>/AlmaPark"
   if path not in sys.path:
       sys.path.insert(0, path)
   os.chdir(path)
   os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```

5. **Static files**: URL `/static/` → directory `/home/<username>/AlmaPark/staticfiles`
6. **Security**: turn on **Force HTTPS**.
7. Press **Reload**. Open the site and sign in with a demo account.

## Updating after a new commit

```bash
cd ~/AlmaPark && workon almapark
git pull
pip install -r requirements.txt
python scripts/compile_translations.py
python manage.py migrate
python manage.py collectstatic --noinput
```

Then press **Reload** on the Web tab. If the seed changed: `python manage.py seed_demo --reset`.

## Troubleshooting

- "Bad Request (400)": the host is missing in `DJANGO_ALLOWED_HOSTS`.
- CSRF error on login: check `DJANGO_CSRF_TRUSTED_ORIGINS` (with `https://`).
- No styles or map: check the static files mapping and run `collectstatic` again.
- Other errors: the **Error log** link on the Web tab.

Keep a tested laptop demo as a fallback (`python manage.py runserver` + `python manage.py simulate`).
