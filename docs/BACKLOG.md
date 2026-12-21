# Development backlog

Use GitHub Issues once the repository exists. The labels below indicate suggested ownership, not confirmed assignment.

## Milestone 0 — foundation

- [x] Starter architecture, local configuration, gitignore, documented setup
- [x] First user and parking models, migrations, seed data
- [x] Basic catalogue, login, profile and CRUD for initial entities
- [x] Basic language catalogs and search
- [ ] Team clones repository and runs tests locally

## Milestone 1 — working Final MVP (priority P0) — backend done in v1.0

| Issue | Status | Acceptance test (automated) |
| --- | --- | --- |
| Interactive Leaflet map & JSON API | Done (basic UI) | `apps/parkings/tests.py` API tests |
| Reservation model, service and migrations | Done | `apps/reservations/tests.py`: no double booking, one per user, expiry |
| Reservation pages & cancellation | Done (basic UI) | reserve, cancel, arrive, foreign cancel denied |
| Operator dashboard | Done | own parkings only, foreign access 403 |
| Complete locale and search | Done | EN/RU/KK tests, search and filter tests |
| Admin and permission audit | Done | driver/operator denied admin, ADMIN role CRUD |
| Final diagrams and exam checklist | Shared | ER/Use-Case match the models |
| Front-end polish on top of the basic templates | Open (front-end) | manual check |
| Integration and demo rehearsal | Open | clean setup, all tests |

## Milestone 2 — implemented in v1.0

- [x] Driver status reports, points and anti-spam.
- [x] Reviews, favourites and in-app notifications.
- [x] Seeded simulation and occupancy snapshots, charts/average-based forecast.

## Future (P2)

Payments, real municipal integration, cameras, sensors, native apps, ML. Not required for the final exam.
