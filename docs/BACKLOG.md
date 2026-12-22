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

## Driver desktop redesign (branch work)

- [x] Map sidebar, catalogue filters, per-parking image slots and shared parking detail panel.
- [x] Shared responsive operator dashboard with assigned parking metrics, map, hourly load and status history. Tested both accounts and denied cross-account writes.
- [x] AlmaPark admin theme, linked model totals and localized sections. Django Admin handles CRUD and history.
- [x] Driver search, favourites, reservations and notifications in the map sidebar. Profile remains a separate page.
- [x] Driver mobile map with three sheet heights, touch and keyboard controls, bottom navigation and shared search.
- [x] Styled driver filters and fixed profile navigation slots. Existing system notifications render in the active EN/RU/KK language.
- [x] Mobile account menu with direct profile, notifications, language and sign-out controls.
- [x] Local Commons previews for 34 zones, credits and reduced-motion-aware interaction effects.
- [ ] Source a reusable Asia Park Almaty photo.
- [x] Five-star review picker and shared local typography across the map and Django pages.

- [x] All demo roles use the redesigned map. Staff keep links to their dashboards.
- [x] Cover authentication for all seven seeded accounts and guest restrictions. Omit credentials from seed output.
