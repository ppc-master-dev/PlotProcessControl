# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for MqttConnector.send().

import pytest
from unittest.mock import MagicMock, patch
from ppc.controllers.connectors.mqtt_connector import MqttConnector


@pytest.fixture
def connector(qtbot):
    with patch('ppc.controllers.connectors.mqtt_connector.MqttPipeline') as MockPipeline:
        mock_pipeline = MagicMock()
        MockPipeline.return_value = mock_pipeline
        conn = MqttConnector("diyPressoOne/settings")
        yield conn, mock_pipeline


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_uses_correct_topic(connector):
    conn, mock_pipeline = connector
    conn.send("pump", 1.0)
    topic = mock_pipeline.send.call_args[0][0]
    assert topic == "diyPressoOne/settings"


def test_send_payload_contains_field_and_value(connector):
    conn, mock_pipeline = connector
    conn.send("pump", 1.0)
    payload = mock_pipeline.send.call_args[0][1]
    assert "pump" in payload
    assert "1.00" in payload
