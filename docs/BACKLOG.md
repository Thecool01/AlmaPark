# Development backlog

Use GitHub Issues once the repository exists. The labels below indicate suggested ownership, not confirmed assignment.

## Milestone 0 — foundation

- [x] Starter architecture, local configuration, gitignore, documented setup
- [x] First user and parking models, migrations, seed data
- [x] Basic catalogue, login, profile and CRUD for initial entities
- [x] Basic language catalogs and search
- [ ] Team clones repository and runs tests locally

## Milestone 1 — working Final MVP (priority P0)

| Suggested issue | Lead | Acceptance test |
| --- | --- | --- |
| Interactive Leaflet map & JSON API | UI + backend | Demo markers and spot counts load; filter by district or availability |
| Reservation model, service and migrations | Backend | Book only an available spot; same user/spot cannot double book |
| Reservation pages & cancellation | UI + backend | Driver can reserve, list, cancel; expiry is handled |
| Operator dashboard | Backend + UI | Operator can update own parkings only; unassigned access denied |
| Complete locale and search | UI | Switch EN/RU/KK; test parking and district results; add reviews if implemented |
| Admin and permission audit | Backend | CRUD and access tests; driver/operator denied admin |
| Final diagrams and exam checklist | Shared | Real schema with minimum 5 entities; 3 actors and 5 use cases |
| Integration and demo rehearsal | Shared | Clean setup, all tests, stable offline fallback |

## Milestone 2 — optional if time allows (P1)

- Driver status reports, points and anti-spam.
- Reviews, favourites and in-app notifications.
- Seeded simulation and occupancy snapshots, charts/average-based forecast.

## Future (P2)

Payments, real municipal integration, cameras, sensors, native apps, ML. Not required for the final exam.
