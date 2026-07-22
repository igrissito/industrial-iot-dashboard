"""FastAPI backend: subscribes to MQTT sensor topics, persists readings to
SQLite, and exposes read endpoints for the dashboard.

Run from the project root with:
    py -m uvicorn backend.main:app --reload
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from backend import database, mqtt_listener

logging.basicConfig(level=logging.INFO)

DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "dashboard"

mqtt_client = mqtt_listener.create_client()


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    mqtt_listener.start(mqtt_client)
    yield
    mqtt_listener.stop(mqtt_client)


app = FastAPI(title="Industrial IoT Monitoring Dashboard", lifespan=lifespan)


def _row_to_dict(row) -> dict:
    return {
        "device_id": row["device_id"],
        "temperature_c": row["temperature_c"],
        "humidity_pct": row["humidity_pct"],
        "vibration_g": row["vibration_g"],
        "anomaly": bool(row["anomaly"]),
        "device_timestamp": row["device_timestamp"],
        "received_at": row["received_at"],
    }


@app.get("/api/devices")
def list_devices():
    return {"devices": database.get_known_devices()}


@app.get("/api/latest")
def latest_readings():
    rows = database.get_latest_readings()
    return {"readings": [_row_to_dict(row) for row in rows]}


@app.get("/api/latest/{device_id}")
def latest_reading_for_device(device_id: str):
    row = database.get_latest_for_device(device_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"No readings for {device_id}")
    return _row_to_dict(row)


@app.get("/api/history/{device_id}")
def history_for_device(device_id: str, minutes: int = 60):
    rows = database.get_history(device_id, minutes)
    return {"device_id": device_id, "minutes": minutes, "readings": [_row_to_dict(r) for r in rows]}


@app.get("/api/history")
def history_all(minutes: int = 60):
    rows = database.get_history(None, minutes)
    return {"minutes": minutes, "readings": [_row_to_dict(r) for r in rows]}


# Serve the dashboard's static files last so /api/* routes above take priority.
app.mount("/", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")
