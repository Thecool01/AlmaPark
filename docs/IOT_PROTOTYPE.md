# AlmaPark — Physical IoT Parking Prototype

## 1. Purpose and status

The physical mini-parking model is a proof of concept for sensing whether an
individual parking space is occupied. It complements the AlmaPark web system and
provides a tangible demonstration for the final presentation.

**Implemented (as reported by the team):** standalone ESP32-based model, HC-SR04
ultrasonic distance detection and red/green LED indication.

**Not implemented:** network communication with AlmaPark, a device registration
system, authenticated sensor ingestion, or live city-wide occupancy monitoring.
The deployed website still displays simulated occupancy. The existing KBTU
sensor-style spot plan is a software demonstration, not an automatically connected
sensor.

## 2. Components

| Component | Role |
| --- | --- |
| ESP32 | Reads the distance measurement and controls the LED indication. |
| HC-SR04 ultrasonic sensor(s) | Detect objects within the model parking space without physical contact. |
| Red/green LED indication | Communicates the detected physical occupancy locally. |
| Miniature parking space and model vehicle | Demonstrate arrival and departure. |

The exact board revision, sensor count, pin assignments, firmware and calibrated
distance threshold have not been supplied; these are intentionally not specified.
This document is a functional description, not a verified wiring guide.

## 3. Operating principle

The ultrasonic sensor emits a pulse and measures the time until its reflection
returns. The controller can estimate distance using `distance = speed_of_sound × round_trip_time / 2`.
The occupancy decision is based on the configured detection threshold for the model.

| Physical condition | Local status | Visual indication |
| --- | --- | --- |
| No vehicle detected | FREE | Green |
| Vehicle detected | OCCUPIED | Red |

A real installation should calibrate the threshold for the mounting position and
filter transient/invalid readings to prevent flicker or incorrect updates.
Invalid or missing readings should be treated as unknown rather than silently as free.

```mermaid
flowchart LR
  A[Model vehicle / parking space] --> B[HC-SR04 distance sensing]
  B --> C[ESP32 occupancy decision]
  C -->|Free| D[Green LED]
  C -->|Occupied| E[Red LED]
```

## 4. Live demonstration

| Step | Action | Expected observation |
| --- | --- | --- |
| 1 | Leave the parking space empty. | Green LED indicates free. |
| 2 | Place the model vehicle in the space. | Red LED indicates occupied. |
| 3 | Remove the vehicle. | Green LED indicates free again. |
| 4 | Repeat the cycle to demonstrate reproducibility. | The indication follows the detected state. |

These are the intended demonstration checks, not independently recorded test
measurements. Capture actual photos/video and record observations before the defense.

## 5. Proposed future integration

```mermaid
flowchart LR
  A[HC-SR04] --> B[ESP32]
  B -. future authenticated HTTPS .-> C[Django ingestion endpoint]
  C -. validation and mapping .-> D[(PostgreSQL)]
  D --> E[Existing JSON API]
  E --> F[AlmaPark map / operator dashboard]
```

Each physical device would be assigned a stable identifier mapped to an existing
parking space. A future authenticated endpoint could receive the measured state,
device identifier and event timestamp. Django would validate the device's
permissions and event ordering, update the physical occupancy in a transaction,
and record a status report. Repeated events should be idempotent. Stale or invalid
sensor data should be labelled unknown and investigated; no credentials should be
embedded in public source code.

The current JSON API is read-only and a dedicated ingestion endpoint does not yet
exist. The current StatusReport source choices do not include a physical sensor
source; adding one would be a future schema/code change, not part of this document.

For a facility, physical free spaces = total monitored spaces minus occupied
spaces, excluding unknown readings from confirmed available capacity. A free
physical space may still be reserved: available-for-booking must also exclude
active unexpired reservations, consistently with existing AlmaPark rules.

## 6. Benefits and limitations

- Demonstrates how manual or simulated availability could evolve into automatic
  occupancy monitoring.
- Potentially reduces manual status reporting and improves timely availability.
- One model is not evidence of deployment-scale reliability: range, mounting,
  reflections, calibration, weather, power, network coverage and maintenance
  require field validation.
- No measured response time, accuracy, cost per space or integration success is
  claimed without evidence.

## 7. Presentation wording

**IoT Smart Parking Prototype**

Our standalone ESP32-based prototype uses HC-SR04 ultrasonic sensing to detect
vehicle presence. Green indicates a free parking space, while red indicates an
occupied space. This demonstrates how future sensor integration could provide
automated physical occupancy data to AlmaPark. The current web application still
uses simulated occupancy, and the hardware is not yet connected to it.

## References

- [HC-SR04 ultrasonic distance sensor specifications (SparkFun)](https://www.sparkfun.com/ultrasonic-distance-sensor-hc-sr04.html)
- [AlmaPark software architecture](SDD.md)
