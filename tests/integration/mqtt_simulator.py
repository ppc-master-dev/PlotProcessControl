# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Synthetic MQTT publisher for integration tests — no hardware required.

import math
import time
import threading
import paho.mqtt.client as mqtt
import pytest

## @brief Publishes synthetic InfluxDB Line Protocol payloads to a local MQTT broker.
## Use publish() for deterministic single-shot test payloads or start_stream() for
## continuous synthetic data. Designed to stand in for the Arduino firmware in integration tests.
class MqttSimulator:

    ## @param broker  Broker address.
    ## @param port    Broker port.
    ## @param topic   Publish topic (must match MqttController subscription).
    def __init__(self, broker: str = "127.0.0.1", port: int = 1883, topic: str = "espresso"):
        self._broker  = broker
        self._port    = port
        self._topic   = topic
        # Same known paho stub gap as ppc/connectors/atomic/mqtt.py — see the comment there.
        self._client  = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)  # pyright: ignore[reportPrivateImportUsage]
        self._running = False
        self._thread  = None

    ## @brief Connect to broker and start paho network loop.
    ## @raises OSError if broker is unreachable.
    def connect(self):
        self._client.connect(self._broker, self._port, keepalive=10)
        self._client.loop_start()

    ## @brief Stop streaming, disconnect, and stop paho network loop.
    def disconnect(self):
        self.stop_stream()
        self._client.loop_stop()
        self._client.disconnect()

    ## @brief Publish a single InfluxDB LP payload.
    ## @param fields      Dict of field_name → numeric value.
    ## @param measurement InfluxDB measurement name (prefix before the space).
    def publish(self, fields: dict, measurement: str = "espresso"):
        parts = []
        for k, v in fields.items():
            if isinstance(v, bool):
                parts.append(f"{k}={'true' if v else 'false'}")
            elif isinstance(v, int):
                parts.append(f"{k}={v}i")
            else:
                parts.append(f"{k}={v:.2f}")
        field_str = ",".join(parts)
        ts_ns     = int(time.time() * 1e9)
        self._client.publish(self._topic, f"{measurement} {field_str} {ts_ns}")

    ## @brief Start publishing synthetic espresso data on a background thread.
    ## @param interval Seconds between publishes.
    def start_stream(self, interval: float = 0.5):
        self._running = True
        self._thread  = threading.Thread(target=self._stream_loop, args=(interval,), daemon=True)
        self._thread.start()

    ## @brief Stop the background stream and wait for the thread to finish.
    def stop_stream(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    def _stream_loop(self, interval: float):
        t = 0
        while self._running:
            self.publish({
                "temperature": 90.0 + 5.0 * math.sin(t * 0.2),
                "pressure":     9.0 + 0.5 * math.sin(t * 0.1),
            })
            time.sleep(interval)
            t += 1


## @brief pytest fixture: connected MqttSimulator, skipped automatically when broker is down.
@pytest.fixture
def mqtt_simulator():
    sim = MqttSimulator()
    try:
        sim.connect()
    except OSError:
        pytest.skip("MQTT broker not reachable — integration test skipped")
    yield sim
    sim.disconnect()
