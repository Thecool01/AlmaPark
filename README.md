# AlmaPark — Smart Parking Almaty

**Urban Parking Management and Reservation System**  
Basics of Information Systems · KBTU · Final Project

A modular Django web application that shows free parking spots in Almaty in real time,
lets drivers reserve spots and report occupancy, gives parking operators a cabinet and
administrators a full admin panel, and analyses occupancy with a simple forecast.

Release **v1.0.0**. Parking locations are real Almaty places (coordinates approximate);
spot counts, prices and occupancy are demo values. Occupancy comes from drivers,
operators and, for the demo, the built-in simulator.

## Features

| Area | What works |
| --- | --- |
| Map | Leaflet map with colour-coded markers, auto-refresh every 5 s, filters |
| Search | Name, address, district; filters by district, type, max price, free spots, EV, disabled spots; sorting |
| Real-time spots | Spot grid per parking (free / occupied / reserved), refreshes every 3 s |
| Sensor pilot | Parkings listed in `ALMAPARK_SENSOR_PARKINGS` (default: KBTU) show a spot-by-spot plan; drivers pick a spot, operators correct single spots. Other parkings use the barrier counter |
| Reservations | Press a spot on the plan and hold it for 15 minutes; cancel, "I have arrived"; no-show is cancelled automatically (max 3 missed per day); the booking closes when the spot becomes occupied |
| Driver reports | Report a spot free/occupied, +5 points, spam protection (cooldown + hourly limit) |
| Reviews & favourites | 1–5 ★ reviews (one per parking), favourites, notification when a full favourite frees up |
| Notifications | In-app notifications in the user's language, unread counter |
| Operator cabinet | Assigned parking totals, map, recent changes and 24-hour load chart. Manage barrier counts, sensor spots, prices, hours and capacity. City comparison is read-only. |
| Admin panel | Django admin, CRUD for all 10 entities, search/filters, review moderation; ADMIN role only |
| Analytics | City occupancy, by type and district, data sources, busiest/best rated, hourly profile and forecast |
| API | `GET /api/parkings/` (same filters as search) and `GET /api/parkings/<id>/` (JSON, read-only) |
| Languages | English, Russian, Kazakh (switcher + per-user preferred language) |
| Simulator | `python manage.py simulate` keeps the map live during the demo |

### Roles (actors)

- **Guest** — map, search, parking pages, analytics.
- **Driver** — everything a guest can do plus reservations, reports, reviews, favourites, notifications, profile.
- **Parking operator** — the same dashboard for both accounts, scoped to assigned parkings.
  Load uses the share of unavailable spots in recorded snapshots over the last 24 complete hours.
  Hours without measurements appear as gaps. Demo occupancy is simulated.
- **Administrator** — admin panel and every operator cabinet.
  The Django Admin home page links to user, parking, reservation and review totals (all statuses).
  The View site link and the operator cabinet’s Map link open the same map with role-specific navigation.
  Standard model lists, forms, actions and the recent activity log remain available.
- **Simulator (system)** — changes spot statuses for the demo.

## Project structure

    config/            settings, URLs
    apps/accounts      User (role, preferred_language, points), registration, profile, admin access
    apps/parkings      District, Parking, ParkingSpot, StatusReport; search, map API, operator cabinet,
                       seed_demo and simulate commands
    apps/reservations  Reservation; booking rules and expiry
    apps/engagement    Review, Favorite, Notification
    apps/analytics     OccupancySnapshot; occupancy model, hourly profile, forecast, dashboard
    templates/, static/, locale/   basic UI, vendored Leaflet and Chart.js, EN/RU/KK catalogs

## Local setup

Requires Python 3.12 (recommended) and Git.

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
    python manage.py runserver

In a second terminal (optional, makes the map "live"):

    python manage.py simulate --interval 3        # add --rush to fill parkings for the demo

- Website / map: http://127.0.0.1:8000/
- Parkings and search: http://127.0.0.1:8000/parkings/
- Analytics: http://127.0.0.1:8000/analytics/
- Operator cabinet: http://127.0.0.1:8000/operator/
- Admin: http://127.0.0.1:8000/admin/
- API: http://127.0.0.1:8000/api/parkings/
- Health: http://127.0.0.1:8000/health/

### Demo accounts

`seed_demo` creates `admin`, `operator` (Dostyk Plaza, Esentai Mall), `operator2` (KBTU) and drivers
`driver`, `aigerim`, `nurlan`, `dana`. In DEBUG mode their password is `almapark123`; otherwise set
`ALMAPARK_DEMO_PASSWORD` or pass `--password`. These accounts are for local demos only.
`python manage.py seed_demo --reset` recreates parkings and history.

If you had a database from v0.1, delete `db.sqlite3` first: the migrations were recreated for v1.0.

## Security

- Role checks in every view: operators manage only their own parkings, the admin panel is limited to the ADMIN role,
  public sign-up always creates a Driver, other roles never keep staff rights.
- All state changes are POST with CSRF tokens; the API is read-only (GET).
- Form validation for every input; database constraints: one active reservation per spot and per user,
  rating 1–5, one review per user and parking, unique spot numbers.
- Reservations run in transactions with row locks; double booking also fails at database level.
- Driver reports: 2-minute cooldown per spot and 20 reports per hour per user.
- Output escaping in templates; the map and spot grid build DOM nodes with `textContent`; open-redirect check on `next`.
- Secrets and hosts from environment variables (`.env.example`); secure cookies, HSTS and SSL redirect when `DJANGO_DEBUG=0`;
  `X-Frame-Options: DENY`, `nosniff`, strict referrer policy.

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
- [ESP32 / HC-SR04 physical parking prototype](docs/IOT_PROTOTYPE.md)
- [Deployment to PythonAnywhere](docs/DEPLOYMENT.md)

## Future development

The team has built a standalone ESP32 + HC-SR04 parking-space occupancy demonstrator with red/green LED feedback. It is not connected to the live Django application; the website still uses demo occupancy. See [the IoT prototype](docs/IOT_PROTOTYPE.md).

Future development includes authenticated sensor integration, cameras and entrance counters, connected-car data, online payment, municipal parking integration, native mobile apps and ML-based forecasting.

## Driver desktop parking photos

The map uses the parking name to look up a stable image key in
[the photo index](static/images/parkings/index.json). Add a square JPEG to
`static/images/parkings/` with that exact key and a lowercase `.jpg` extension.
For example, use `KBTU-1.jpg` for Kazybek Bi and `KBTU-2.jpg` for Abylai Khan.
Each zone-specific file overrides a shared building photo (for example `KBTU.jpg`).
If both are missing the card shows its key. See [image sources](docs/PHOTOS.md)
and update `static/images/parkings/credits.json` when replacing shared photos.
Use the filename stem for credit keys, including zone overrides where applicable.
The `AsiaPark-1.jpg` slot is available for a permitted photo. Refresh the page after adding photos locally.
Include the photos in the normal static files build for production.

## Typography

[Inter](https://github.com/google/fonts/tree/main/ofl/inter) is served locally with its [SIL Open Font License](static/fonts/inter/OFL.txt).
