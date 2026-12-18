# Deployment (planned)

The starter is configured for local SQLite development. Hosting is not yet connected.
For the exam, first deliver a reliable local demo. PythonAnywhere is a candidate host.

Before public deployment:

- Use a production WSGI server and a supported host; never expose runserver.
- Set DJANGO_DEBUG=0, a strong DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS and the appropriate DJANGO_CSRF_TRUSTED_ORIGINS in environment settings.
- Configure HTTPS, static file serving and database persistence; use collectstatic.
- Run migrations and check permissions, locale files, map attribution, and tests on the deployment.
- Run python manage.py check --deploy and review applicable warnings before exposing the app publicly.
- Use demo-only data. Do not commit the credentials or local database.
- A background simulator needs a host-supported scheduling strategy; avoid assuming it runs continuously.

Keep a tested laptop demo and video as fallback.
