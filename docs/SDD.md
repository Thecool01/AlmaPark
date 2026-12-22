# AlmaPark — Software Design Description (draft)

## Architecture

Django modular monolith (MVT), SQLite for local development, HTML/CSS/JS templates. Bootstrap, Leaflet + OSM and Chart.js are planned optional frontend libraries; add them when implementing the relevant feature. Use one shared codebase, not separate versions.

```mermaid
flowchart LR
    U[Browser] --> V[Django views and templates]
    V --> A[Accounts]
    V --> P[Parkings]
    V --> R[Reservations]
    V --> E[Engagement]
    V --> N[Analytics]
    A --> D[(Django ORM / SQLite)]
    P --> D
    R --> D
    E --> D
    N --> D
    S[Demo simulator] -. planned .-> P
```

## Folder ownership

- config/ — global settings, router, WSGI/ASGI.
- apps/core/ and templates/core/ — shared pages, health.
- apps/accounts/ — user model, authentication, profile and role handling.
- apps/parkings/ — district, parking, spot models, catalogue, operator services, simulation.
- apps/reservations/ — booking transactions, expiry, cancellation (planned).
- apps/engagement/ — status reports, reviews, favorites, notifications (planned).
- apps/analytics/ — snapshot history and forecast (planned).
- templates/, static/, locale/ — editable presentation and translations.

## Data design

Starter tables: User, District, Parking, ParkingSpot. Target tables (not all implemented):

| Entity | PK | FK | Purpose |
| --- | --- | --- | --- |
| User | id | — | Login, role, language, points |
| District | id | — | Parking district |
| Parking | id | district_id, operator_id → User | Facility, coordinates, rate |
| ParkingSpot | id | parking_id | Physical occupancy and spot number |
| Reservation | id | user_id, spot_id | Start, expiry, status |
| StatusReport | id | spot_id, nullable user_id | Status source and timestamp |
| Review | id | user_id, parking_id | Review and rating |
| Favorite | id | user_id, parking_id | Saved parking |
| Notification | id | user_id, parking_id | In-app update |
| OccupancySnapshot | id | parking_id | Historical demo occupancy |

Add Reservation next so the implemented model reaches five entities. Create final ER diagram only from the completed models and migrations. Store exports in docs/diagrams/.

## Booking and access rules to implement

- Physical occupancy (FREE/OCCUPIED) is independent of active reservation.
- Available = physically free AND no active, unexpired reservation.
- Reservation uses an atomic service, checks uniqueness for active driver and spot, and handles concurrent requests and expired reservations. Test on chosen DB.
- Simulator/status reports must not overwrite or release a reservation.
- Public registration always creates a Driver. Operator checks require both role and ownership of the specific parking. Admin access is separate from operator role.
- Use Django Admin for CRUD with both ADMIN role and staff privileges assigned intentionally; keep operator accounts non-staff.
- Store demo updates in StatusReport with source and timestamp. Use simulated snapshots only until real sources are available.

## Planned endpoints

| Route | Purpose |
| --- | --- |
| / | Home |
| /parkings/ | Catalogue + search |
| /parkings/{id}/ | Spot details |
| /accounts/register/ | Register |
| /accounts/login/ | Sign in |
| /accounts/profile/ | Profile |
| /admin/ | Django Admin |
| /map/ | Map (planned) |
| /api/parkings/ | Demo availability API (planned) |
| /reservations/ | Booking/history (planned) |
| /operator/ | Operator dashboard (planned) |
| /analytics/ | Analytics (planned) |

Use Django forms/POST and CSRF for all state-changing actions. Do not publish real availability claims.

## Physical IoT proof of concept (separate from the web application)

The team built a standalone mini-parking model with an ESP32, HC-SR04 ultrasonic
distance sensing and red/green LED indication. The model demonstrates the
physical FREE/OCCUPIED signal locally; it does not currently transmit readings
to Django, PostgreSQL or the deployed website. The KBTU sensor-style interface
continues to use demonstration data.

A future integration would link authenticated device events to the corresponding
ParkingSpot, validate and persist physical occupancy and record the event source.
Reservation state remains separate. See [IoT prototype](IOT_PROTOTYPE.md) for
demonstration steps, limitations and proposed integration.
