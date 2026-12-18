# AlmaPark — Software Requirements Specification (draft)

Source: teammate's SRS + SDD concept dated 18 December 2026. The scope is preserved, but implementation claims are reset to reflect the actual starter.

## Aim

Develop an academic urban parking information system that helps Almaty drivers discover parking, inspect availability and reserve a space using demonstration data.

## Objectives

1. Create a database of parking facilities, districts and individual spots.
2. Make parking discoverable through a catalogue, interactive map and multi-entity search.
3. Enable driver registration, reservation and cancellation with reliable availability.
4. Enable operators to manage their parking and administrators to manage system records.
5. Support EN/RU/KK, feedback and simulated occupancy analytics.

## Actors

Guest (browse/search), Driver (account and booking), Operator (assigned facilities), Administrator (global management). Simulator is a demo data source, not an account role.

## Functional requirements

| ID | Requirement | Priority | v0.1 status |
| --- | --- | --- | --- |
| FR-01 | Register, login, logout | Must | Starter working |
| FR-02 | DRIVER / OPERATOR / ADMIN with role checks | Must | Role field + admin role/staff check; operator pending |
| FR-03 | Interactive map with current demo availability, polling | Must | Planned |
| FR-04 | Filter by district and availability | Should | District text search only |
| FR-05 | Parking detail with spots, rate, hours | Must | Starter working; map/rating pending |
| FR-06 | Status report and points | Should | Planned |
| FR-07 | One active booking per driver; reserve free spot for 1–3 hours | Must | Planned |
| FR-08 | Cancel booking; expiry releases reservation | Must | Planned |
| FR-09 | Reviews and rating | Should | Planned |
| FR-10 | Favorites | Should | Planned |
| FR-11 | In-app notification on free spot | Could | Planned |
| FR-12 | Profile with role/points/history | Must | Basic profile; history pending |
| FR-13 | Search by 2–3 entity types | Must | Parking and district search; further verification pending |
| FR-14 | EN/RU/KK interface | Must | Initial translations; full final coverage pending |
| FR-15 | Operator dashboard for assigned parkings | Must | Planned |
| FR-16 | Occupancy analytics | Could | Planned |
| FR-17 | Historical-average forecast | Could | Planned |
| FR-18 | Admin CRUD and roles | Must | Starter entities; expand and verify |
| FR-19–22 | Courtyards, blocked-car alerts, rewards, sensors/API | Future | Out of examination scope |

## Non-functional targets (not yet performance-tested)

- Responsive web interface at 360px and above.
- Secure password hashing and server-side authorization, CSRF protection and data validation.
- Accurate availability within the demo system; show last update time and label all simulated data.
- Correct transactional booking invariants, expiry and cancellation.
- Local fallback when internet map tiles are unavailable.
- Avoid real personal data, license plates, payment credentials or external sensor integrations.

## Acceptance

The final exam requires working functionality, not just design documents. See EXAM_CHECKLIST.md. Every feature must be verified before claiming completion.
