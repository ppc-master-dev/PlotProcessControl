# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Integration tests: MQTT receive → InfluxParser → SignalFilter pipeline (no Qt required).

import threading
import pytest
from ppc.controllers.connections.mqtt import MqttController
from ppc.controllers.parsers.influx_parser import InfluxParser
from ppc.controllers.filters.signal_filter import SignalFilter
from tests.integration.mqtt_simulator import MqttSimulator


def _latch(results: list, event: threading.Event, target_count: int = 1):
    """Return a callback that appends to results and sets event after target_count calls."""
    def cb(value):
        results.append(value)
        if len(results) >= target_count:
            event.set()
    return cb


def test_raw_payload_received(mqtt_simulator, mqtt_ctrl):
    arrived = threading.Event()
    received = []

    mqtt_ctrl.set_output_callback(_latch(received, arrived))
    mqtt_simulator.publish({"temperature": 93.5})

    assert arrived.wait(timeout=2.0), "No payload received within timeout"
    assert "temperature=93.50" in received[0]
    assert "espresso" in received[0]


def test_parse_pipeline(mqtt_simulator, mqtt_ctrl):
    arrived = threading.Event()
    results = []
    parser  = InfluxParser()

    def on_message(payload):
        results.append(parser.parse(payload))
        arrived.set()

    mqtt_ctrl.set_output_callback(on_message)
    mqtt_simulator.publish({"temperature": 93.5, "pressure": 9.0})

    assert arrived.wait(timeout=2.0), "Parse result did not arrive within timeout"
    d = results[0]
    assert d["temperature"] == pytest.approx(93.5, abs=1e-2)
    assert d["pressure"]    == pytest.approx(9.0,  abs=1e-2)
    assert "time" in d


def test_signal_filter_in_pipeline(mqtt_simulator, mqtt_ctrl):
    done    = threading.Event()
    results = []
    parser  = InfluxParser()
    filt    = SignalFilter(window=3, max_delta=5.0)

    def on_message(payload):
        d = parser.parse(payload)
        if "temperature" in d:
            results.append(filt.update(d["temperature"]))
        if len(results) >= 2:
            done.set()

    mqtt_ctrl.set_output_callback(on_message)
    mqtt_simulator.publish({"temperature": 90.0})   # accepted — baseline
    mqtt_simulator.publish({"temperature": 200.0})  # outlier  — delta 110 >> max_delta 5

    assert done.wait(timeout=3.0), "Did not receive both messages within timeout"
    assert results[0] == pytest.approx(90.0)
    assert results[1] is None


def test_wrong_topic_not_received(mqtt_broker, test_port):
    arrived  = threading.Event()
    connected = threading.Event()

    ctrl = MqttController()
    ctrl.set_settings(port=test_port, topic="espresso")
    ctrl.set_output_callback(lambda _: arrived.set())
    ctrl.set_status_callback(lambda _name, ok: connected.set() if ok else None)
    ctrl.start_connection()
    assert connected.wait(timeout=3.0), "Controller did not connect"

    sim = MqttSimulator(broker="127.0.0.1", port=test_port, topic="other_topic")
    sim.connect()
    sim.publish({"temperature": 99.0})

    assert not arrived.wait(timeout=1.0), "Message on wrong topic must not be received"

    sim.disconnect()
    ctrl.stop_connection()
