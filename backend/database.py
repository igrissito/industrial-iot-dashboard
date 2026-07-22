"""SQLite storage for sensor readings.

Every function opens its own short-lived connection. The MQTT client runs
in a background thread separate from the FastAPI request-handling thread,
and SQLite connections are not safe to share across threads, so
"one connection per call" is the simplest safe pattern here.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "iot_data.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                temperature_c REAL,
                humidity_pct REAL,
                vibration_g REAL,
                anomaly INTEGER NOT NULL DEFAULT 0,
                device_timestamp TEXT,
                received_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_readings_device_time "
            "ON readings (device_id, received_at)"
        )
        conn.commit()


def insert_reading(
    device_id: str,
    temperature_c: float,
    humidity_pct: float,
    vibration_g: float,
    anomaly: bool,
    device_timestamp: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO readings
                (device_id, temperature_c, humidity_pct, vibration_g, anomaly, device_timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (device_id, temperature_c, humidity_pct, vibration_g, int(anomaly), device_timestamp),
        )
        conn.commit()


def get_known_devices() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT device_id FROM readings ORDER BY device_id"
        ).fetchall()
        return [row["device_id"] for row in rows]


def get_latest_readings() -> list[sqlite3.Row]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT r.* FROM readings r
            INNER JOIN (
                SELECT device_id, MAX(id) AS max_id
                FROM readings
                GROUP BY device_id
            ) latest ON r.device_id = latest.device_id AND r.id = latest.max_id
            ORDER BY r.device_id
            """
        ).fetchall()
        return rows


def get_latest_for_device(device_id: str) -> sqlite3.Row | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM readings WHERE device_id = ? ORDER BY id DESC LIMIT 1",
            (device_id,),
        ).fetchone()
        return row


def get_history(device_id: str | None, minutes: int) -> list[sqlite3.Row]:
    with get_connection() as conn:
        if device_id:
            rows = conn.execute(
                """
                SELECT * FROM readings
                WHERE device_id = ? AND received_at >= datetime('now', ?)
                ORDER BY received_at ASC
                """,
                (device_id, f"-{minutes} minutes"),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM readings
                WHERE received_at >= datetime('now', ?)
                ORDER BY received_at ASC
                """,
                (f"-{minutes} minutes",),
            ).fetchall()
        return rows
