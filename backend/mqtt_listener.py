"""Background MQTT subscriber that persists every sensor reading to SQLite.

Subscribes to factory/+/sensors on the same public broker the simulator
publishes to, and stores each incoming JSON payload via database.insert_reading.
Runs its network loop on a background thread (paho's loop_start) so it never
blocks the FastAPI event loop.
"""

import json
import logging

import paho.mqtt.client as mqtt

from backend import database

logger = logging.getLogger("mqtt_listener")

BROKER_HOST = "test.mosquitto.org"
BROKER_PORT = 1883
TOPIC_FILTER = "factory/+/sensors"


def _on_connect(client, userdata, flags, rc):
    if rc == 0:
        logger.info("Connected to MQTT broker %s:%s", BROKER_HOST, BROKER_PORT)
        client.subscribe(TOPIC_FILTER)
    else:
        logger.error("MQTT connection failed with code %s", rc)


def _on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        database.insert_reading(
            device_id=payload["device_id"],
            temperature_c=payload.get("temperature_c"),
            humidity_pct=payload.get("humidity_pct"),
            vibration_g=payload.get("vibration_g"),
            anomaly=payload.get("anomaly", False),
            device_timestamp=payload.get("timestamp"),
        )
    except (json.JSONDecodeError, KeyError) as exc:
        logger.warning("Dropping malformed message on %s: %s", msg.topic, exc)


def create_client() -> mqtt.Client:
    client = mqtt.Client(client_id="iot-dashboard-backend")
    client.on_connect = _on_connect
    client.on_message = _on_message
    return client


def start(client: mqtt.Client) -> None:
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()


def stop(client: mqtt.Client) -> None:
    client.loop_stop()
    client.disconnect()
