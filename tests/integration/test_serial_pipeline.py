# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Integration tests: Serial receive → InfluxParser pipeline (no Qt, no hardware required).

import threading
from unittest.mock import patch, MagicMock
import pytest
from ppc.controllers.connections.serial import SerialController
from ppc.controllers.parsers.influx_parser import InfluxParser


def _make_serial_mock(lines: list[str]):
    """Return a mock serial.Serial that yields encoded lines then returns empty reads indefinitely."""
    encoded = [l.encode() + b"\n" for l in lines]

    def _readline():
        yield from encoded
        while True:
            yield b""

    mock_serial = MagicMock()
    mock_serial.is_open = True
    mock_serial.readline.side_effect = _readline()
    return mock_serial


def test_raw_payload_received():
    arrived = threading.Event()
    received = []

    ctrl = SerialController()
    ctrl.set_output_callback(lambda p: (received.append(p), arrived.set()))

    with patch("serial.Serial", return_value=_make_serial_mock(["espresso t_act=91.5"])):
        ctrl.start_connection()
        assert arrived.wait(timeout=2.0), "No payload received within timeout"
        ctrl.stop_connection()

    assert received[0] == "espresso t_act=91.5"


def test_parse_pipeline():
    arrived = threading.Event()
    results = []
    parser  = InfluxParser()

    ctrl = SerialController()
    def on_payload(p):
        results.append(parser.parse(p))
        arrived.set()
    ctrl.set_output_callback(on_payload)

    payload = "espresso t_act=91.5,t_set=93.0,h_pwr=0.42"
    with patch("serial.Serial", return_value=_make_serial_mock([payload])):
        ctrl.start_connection()
        assert arrived.wait(timeout=2.0), "Parse result did not arrive within timeout"
        ctrl.stop_connection()

    d = results[0]
    assert d["t_act"] == pytest.approx(91.5, abs=1e-2)
    assert d["t_set"] == pytest.approx(93.0, abs=1e-2)
    assert d["h_pwr"] == pytest.approx(0.42, abs=1e-2)
    assert "time" in d


def test_status_callback_on_connect():
    statuses = []
    connected_event = threading.Event()

    def on_status(name, connected):
        statuses.append((name, connected))
        if connected:
            connected_event.set()

    ctrl = SerialController()
    ctrl.set_status_callback(on_status)

    with patch("serial.Serial", return_value=_make_serial_mock([])):
        ctrl.start_connection()
        assert connected_event.wait(timeout=2.0), "Connected status not received within timeout"
        ctrl.stop_connection()

    assert ("Serial", True)  in statuses
    assert ("Serial", False) in statuses


def test_status_callback_on_error():
    import serial as pyserial
    statuses = []
    ctrl = SerialController()
    ctrl.set_status_callback(lambda name, connected: statuses.append((name, connected)))

    with patch("serial.Serial", side_effect=pyserial.SerialException("port not found")):
        ctrl.start_connection()

    assert statuses == [("Serial", False)]


def test_empty_lines_ignored():
    arrived = threading.Event()
    received = []

    ctrl = SerialController()
    ctrl.set_output_callback(lambda p: (received.append(p), arrived.set()))

    lines = ["", "   ", "espresso t_act=88.0"]
    with patch("serial.Serial", return_value=_make_serial_mock(lines)):
        ctrl.start_connection()
        assert arrived.wait(timeout=2.0), "No payload received within timeout"
        ctrl.stop_connection()

    assert len(received) == 1
    assert received[0] == "espresso t_act=88.0"
