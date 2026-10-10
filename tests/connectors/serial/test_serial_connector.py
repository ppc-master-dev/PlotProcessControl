# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for SerialConnector.send() and pipeline wiring.

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.serial.serial_connector import SerialConnector


@pytest.fixture
def connector(qtbot):
    with patch('ppc.connectors.serial.serial_connector.SerialPipeline') as MockPipeline:
        mock_pipeline = MagicMock()
        mock_pipeline.get_settings.return_value = {"port": "/dev/ttyACM0", "baudrate": 115200}
        MockPipeline.return_value = mock_pipeline
        conn = SerialConnector("input")
        yield conn, mock_pipeline


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_forwards_tag_and_value_to_pipeline(connector):
    conn, mock_pipeline = connector
    conn.send("pump", 1.0)
    mock_pipeline.send.assert_called_once_with("pump", 1.0)


# ── pipeline output wiring ──────────────────────────────────────────────────────

def test_pipeline_output_callback_emits_raw_data(qtbot, connector):
    conn, mock_pipeline = connector
    output_cb = mock_pipeline.set_output_callback.call_args[0][0]
    with qtbot.waitSignal(conn._raw_data, timeout=1000) as sig:
        output_cb({"temp": 91.5})
    assert sig.args[0]["temp"] == pytest.approx(91.5)


# ── load_settings() / save_settings() ───────────────────────────────────────────

def _qsettings():
    from ppc.platform.app_identity import app_settings
    return app_settings()


def test_load_settings_applies_persisted_values(connector):
    conn, mock_pipeline = connector
    s = _qsettings()
    s.remove("serial")
    s.beginGroup("serial")
    s.setValue("port", "/dev/ttyUSB1")
    s.setValue("baudrate", 57600)
    s.endGroup()

    conn.load_settings(s)

    mock_pipeline.set_settings.assert_called_once_with(port="/dev/ttyUSB1", baudrate=57600)
    s.remove("serial")


## @note Values here happened to already match the constructor defaults (the drift was only
## latent for Serial, unlike MQTT) — but the fallback is now "whatever's already set" via
## get_settings(), not an independently maintained literal, same fix as MqttConnector.
def test_load_settings_applies_defaults_when_empty(connector):
    conn, mock_pipeline = connector
    s = _qsettings()
    s.remove("serial")

    conn.load_settings(s)

    mock_pipeline.set_settings.assert_called_once_with(port="/dev/ttyACM0", baudrate=115200)


def test_save_settings_writes_current_values(connector):
    conn, mock_pipeline = connector
    mock_pipeline.get_settings.return_value = {"port": "/dev/ttyUSB1", "baudrate": 57600}
    s = _qsettings()
    s.remove("serial")

    conn.save_settings(s)

    s.beginGroup("serial")
    assert s.value("port") == "/dev/ttyUSB1"
    assert int(s.value("baudrate")) == 57600
    s.endGroup()
    s.remove("serial")


def test_should_auto_connect_is_always_false(connector):
    conn, _ = connector
    s = _qsettings()
    s.remove("serial")
    s.setValue("serial/port", "/dev/ttyUSB1")

    assert conn.should_auto_connect(s) is False
    s.remove("serial")
