"""
Standalone simulator for 3 ESP32 factory-floor devices.

Publishes JSON sensor readings (temperature, humidity, vibration) to a
public MQTT broker every 5 seconds on topics factory/<device_id>/sensors.
Values drift realistically over time (random walk) with occasional
anomaly spikes to exercise downstream alerting/monitoring later.

Run standalone: py simulator.py
"""

import json
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

BROKER_HOST = "test.mosquitto.org"
BROKER_PORT = 1883
PUBLISH_INTERVAL_SECONDS = 5
ANOMALY_PROBABILITY = 0.03  # ~3% chance per publish, per device

DEVICE_IDS = ["device1", "device2", "device3"]


@dataclass
class SensorState:
    """Tracks the current drifting baseline for one device's sensors."""

    temperature: float = field(default_factory=lambda: random.uniform(35.0, 45.0))
    humidity: float = field(default_factory=lambda: random.uniform(40.0, 55.0))
    vibration: float = field(default_factory=lambda: random.uniform(0.1, 0.4))

    def step(self):
        """Advance each value with a small random walk, clamped to plausible ranges."""
        self.temperature += random.uniform(-0.4, 0.4)
        self.temperature = min(max(self.temperature, 20.0), 60.0)

        self.humidity += random.uniform(-0.8, 0.8)
        self.humidity = min(max(self.humidity, 20.0), 80.0)

        self.vibration += random.uniform(-0.03, 0.03)
        self.vibration = min(max(self.vibration, 0.0), 1.0)

    def reading(self, anomaly: bool) -> dict:
        temperature = self.temperature
        humidity = self.humidity
        vibration = self.vibration

        if anomaly:
            # Spike one or more sensors well outside normal operating range.
            spike_choice = random.choice(["temperature", "vibration", "both"])
            if spike_choice in ("temperature", "both"):
                temperature += random.uniform(15.0, 30.0)
            if spike_choice in ("vibration", "both"):
                vibration += random.uniform(1.5, 3.0)

        return {
            "temperature_c": round(temperature, 2),
            "humidity_pct": round(humidity, 2),
            "vibration_g": round(vibration, 3),
            "anomaly": anomaly,
        }


def build_payload(device_id: str, state: SensorState) -> dict:
    anomaly = random.random() < ANOMALY_PROBABILITY
    payload = {
        "device_id": device_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload.update(state.reading(anomaly))
    return payload


def main():
    client = mqtt.Client(client_id="iot-dashboard-simulator")
    print(f"Connecting to {BROKER_HOST}:{BROKER_PORT} ...")
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()

    states = {device_id: SensorState() for device_id in DEVICE_IDS}

    try:
        while True:
            for device_id in DEVICE_IDS:
                state = states[device_id]
                state.step()
                payload = build_payload(device_id, state)
                topic = f"factory/{device_id}/sensors"
                client.publish(topic, json.dumps(payload), qos=0)
                tag = " ANOMALY" if payload["anomaly"] else ""
                print(f"[{payload['timestamp']}] {topic} -> {payload}{tag}")
            time.sleep(PUBLISH_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nStopping simulator...")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
