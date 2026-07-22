# Industrial IoT Monitoring Dashboard — Phase 1

A minimal end-to-end pipeline for monitoring simulated factory-floor sensors:
simulated ESP32 devices publish over MQTT, a FastAPI backend ingests and
stores readings in SQLite, and a lightweight dashboard shows live values and
recent history.

## Architecture

```
 +------------------+        +---------------------------+        +----------------------+
 |  simulator.py     |        |  test.mosquitto.org       |        |  FastAPI backend      |
 |  (3 fake ESP32s)  | -----> |  public MQTT broker       | -----> |  backend/main.py      |
 |                   | publish|  topics:                  |subscribe|  + mqtt_listener.py   |
 |  drifting values  |        |  factory/device1/sensors  |        |  + database.py        |
 |  + anomaly spikes |        |  factory/device2/sensors  |        |                       |
 |  every 5s         |        |  factory/device3/sensors  |        |  stores every reading |
 +------------------+        +---------------------------+        |  in SQLite w/ ts      |
                                                                    +-----------+----------+
                                                                                |
                                                                     HTTP  /api/latest
                                                                     HTTP  /api/history
                                                                                |
                                                                                v
                                                                    +----------------------+
                                                                    |  dashboard/index.html |
                                                                    |  (served as static    |
                                                                    |   files by FastAPI)   |
                                                                    |                       |
                                                                    |  live tiles (5s poll) |
                                                                    |  last-hour line chart |
                                                                    |  (20s poll)           |
                                                                    +----------------------+
```

Data flow: `simulator.py` and the backend are two independent MQTT clients
talking through the public broker — the backend never talks to the simulator
directly, which mirrors how real ESP32 devices would publish in production.

## Project layout

```
iot-dashboard/
├── simulator.py          # standalone script simulating 3 ESP32 devices
├── backend/
│   ├── main.py            # FastAPI app: lifespan, API routes, static mount
│   ├── mqtt_listener.py    # background paho-mqtt subscriber
│   └── database.py         # SQLite schema + queries
├── dashboard/
│   └── index.html          # single-page dashboard (vanilla HTML/CSS/JS)
├── requirements.txt
└── venv/                   # local virtualenv (not committed)
```

## Setup

```
py -m venv venv
venv\Scripts\pip install -r requirements.txt
```

## Running

Open two terminals from the project root.

**Terminal 1 — simulator:**
```
venv\Scripts\python simulator.py
```

**Terminal 2 — backend + dashboard:**
```
venv\Scripts\python -m uvicorn backend.main:app --reload
```

Then open http://127.0.0.1:8000/ in a browser. The dashboard is served by
the same FastAPI app as the API, so nothing else needs to run.

Both the simulator and the backend connect independently to the public
`test.mosquitto.org` broker — no local MQTT broker to install. Because it's
a shared public broker, topics are not private; anyone else's client
publishing on the same `factory/deviceN/sensors` topics would show up too.
This is fine for Phase 1 experimentation but is called out explicitly in
the roadmap below.

## API

| Endpoint | Description |
|---|---|
| `GET /api/devices` | List device IDs seen so far |
| `GET /api/latest` | Latest reading for every device |
| `GET /api/latest/{device_id}` | Latest reading for one device |
| `GET /api/history?minutes=60` | All readings across devices in the last N minutes |
| `GET /api/history/{device_id}?minutes=60` | Readings for one device in the last N minutes |

## Roadmap

Phase 1 intentionally keeps things simple (SQLite, no auth, public broker,
simulated hardware). Planned next steps, roughly in priority order:

- **PostgreSQL + Docker** — replace SQLite with Postgres and containerize
  the simulator, backend, and database with Docker Compose for a
  reproducible multi-service deployment.
- **Auth** — add authentication/authorization to the API and dashboard
  (API keys or OAuth) before this is exposed beyond a local machine.
- **Alarm rules** — configurable thresholds per metric/device that trigger
  alerts (e.g. webhook, email, or an in-dashboard alert feed) instead of
  just tagging anomalies in the stored data.
- **CSV export** — endpoint and dashboard button to export a device's
  history over a chosen time range for offline analysis.
- **Real ESP32 hardware** — replace `simulator.py` with firmware on actual
  ESP32 boards publishing to a private/self-hosted MQTT broker (e.g.
  Mosquitto or EMQX) instead of the public test broker.
