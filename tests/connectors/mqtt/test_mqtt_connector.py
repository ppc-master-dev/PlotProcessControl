# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for MqttConnector.send().

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.mqtt.mqtt_connector import MqttConnector


@pytest.fixture
def connector(qtbot):
    with patch('ppc.connectors.mqtt.mqtt_connector.MqttPipeline') as MockPipeline:
        mock_pipeline = MagicMock()
        mock_pipeline.get_settings.return_value = {
            "broker": "127.0.0.1", "port": 1883,
            "topic": "diyPressoOne/settings", "publish_topic": "diyPressoOne/settings",
            "keep_alive_time": 60,
        }
        MockPipeline.return_value = mock_pipeline
        conn = MqttConnector("diyPressoOne/settings", "diyPressoOne/settings", "input")
        yield conn, mock_pipeline


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_forwards_tag_and_value_to_pipeline(connector):
    conn, mock_pipeline = connector
    conn.send("pump", 1.0)
    mock_pipeline.send.assert_called_once_with("pump", 1.0)


# ── load_settings() / save_settings() / should_auto_connect() ──────────────────

def _qsettings():
    from ppc.platform.app_identity import app_settings
    return app_settings()


def test_load_settings_applies_persisted_values(connector):
    conn, mock_pipeline = connector
    s = _qsettings()
    s.remove("mqtt")
    s.beginGroup("mqtt")
    s.setValue("broker", "10.0.0.5")
    s.setValue("port", 8883)
    s.setValue("topic", "custom/topic")
    s.setValue("publish_topic", "custom/publish")
    s.setValue("keep_alive", 30)
    s.endGroup()

    conn.load_settings(s)

    mock_pipeline.set_settings.assert_called_once_with(
        broker="10.0.0.5", port=8883, topic="custom/topic",
        publish_topic="custom/publish", keep_alive_time=30)
    s.remove("mqtt")


## @note Regression test for the topic drift bug (T106): the fallback used to be a second,
## independently maintained literal ("diyPressoOne", missing "/settings") that had drifted
## out of sync with config.py's CONNECTOR_CONFIG. It's now simply "whatever's already set" —
## this asserts the constructor's value survives untouched when nothing is persisted.
def test_load_settings_applies_defaults_when_empty(connector):
    conn, mock_pipeline = connector
    s = _qsettings()
    s.remove("mqtt")

    conn.load_settings(s)

    mock_pipeline.set_settings.assert_called_once_with(
        broker="127.0.0.1", port=1883, topic="diyPressoOne/settings",
        publish_topic="diyPressoOne/settings", keep_alive_time=60)


def test_save_settings_writes_current_values(connector):
    conn, mock_pipeline = connector
    mock_pipeline.get_settings.return_value = {
        "broker": "10.0.0.5", "port": 8883, "topic": "custom/topic",
        "publish_topic": "custom/publish", "keep_alive_time": 30,
    }
    s = _qsettings()
    s.remove("mqtt")

    conn.save_settings(s)

    s.beginGroup("mqtt")
    assert s.value("broker") == "10.0.0.5"
    assert int(s.value("port")) == 8883
    assert s.value("topic") == "custom/topic"
    assert s.value("publish_topic") == "custom/publish"
    assert int(s.value("keep_alive")) == 30
    s.endGroup()
    s.remove("mqtt")


def test_should_auto_connect_true_when_broker_persisted(connector):
    conn, _ = connector
    s = _qsettings()
    s.remove("mqtt")
    s.setValue("mqtt/broker", "10.0.0.5")

    assert conn.should_auto_connect(s) is True
    s.remove("mqtt")


def test_should_auto_connect_false_when_nothing_persisted(connector):
    conn, _ = connector
    s = _qsettings()
    s.remove("mqtt")

    assert conn.should_auto_connect(s) is False
