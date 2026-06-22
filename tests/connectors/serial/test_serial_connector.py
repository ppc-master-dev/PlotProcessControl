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
        MockPipeline.return_value = mock_pipeline
        conn = SerialConnector()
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
