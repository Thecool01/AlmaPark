# reservations

Reservation model and booking rules (`services.py`): 15-minute holds of a chosen spot, one active per user and per spot, transactional; no-shows are cancelled automatically (max 3 missed a day); a booking closes when its spot becomes occupied (driver, operator or simulator). Physical occupancy is not changed by a booking.
