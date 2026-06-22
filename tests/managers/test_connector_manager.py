# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ConnectorManager.

import pytest
from unittest.mock import MagicMock, patch
from ppc.managers.connector_manager import ConnectorManager


@pytest.fixture
def manager(qtbot):
    mock_mqtt   = MagicMock()
    mock_serial = MagicMock()
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate',
               return_value=[mock_mqtt, mock_serial]):
        mgr = ConnectorManager()
        yield mgr, mock_mqtt, mock_serial


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_calls_all_connectors(manager):
    mgr, mock_mqtt, mock_serial = manager
    mgr.send("pump", 1.0)
    mock_mqtt.send.assert_called_once_with("pump", 1.0)
    mock_serial.send.assert_called_once_with("pump", 1.0)


def test_send_does_not_skip_second_connector(manager):
    mgr, mock_mqtt, mock_serial = manager
    mgr.send("temp", 93.5)
    assert mock_serial.send.call_count == 1
