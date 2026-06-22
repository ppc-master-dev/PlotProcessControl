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
        MockPipeline.return_value = mock_pipeline
        conn = MqttConnector("diyPressoOne/settings")
        yield conn, mock_pipeline


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_forwards_tag_and_value_to_pipeline(connector):
    conn, mock_pipeline = connector
    conn.send("pump", 1.0)
    mock_pipeline.send.assert_called_once_with("pump", 1.0)
