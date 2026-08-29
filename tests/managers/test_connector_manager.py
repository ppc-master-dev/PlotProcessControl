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
    mock_mqtt.accepts_tag.side_effect = lambda tag: tag == "t_set"
    mock_serial.accepts_tag.return_value = True  # analogous to _send_tags is None: accepts all
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate',
               return_value=[mock_mqtt, mock_serial]):
        mgr = ConnectorManager()
        yield mgr, mock_mqtt, mock_serial


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_routes_to_declared_connector(manager):
    mgr, mock_mqtt, mock_serial = manager
    mgr.send("t_set", 93.5)
    mock_mqtt.send.assert_called_once_with("t_set", 93.5)


def test_send_skips_connector_without_matching_tag(manager):
    mgr, mock_mqtt, mock_serial = manager
    mgr.send("unknown_tag", 1.0)
    mock_mqtt.send.assert_not_called()


def test_send_reaches_connector_that_accepts_all_tags(manager):
    mgr, mock_mqtt, mock_serial = manager
    mgr.send("anything", 5.0)
    mock_serial.send.assert_called_once_with("anything", 5.0)


# ── load_settings() ──────────────────────────────────────────────────────────────

def test_load_settings_delegates_to_each_connector(manager):
    mgr, mock_mqtt, mock_serial = manager
    mock_mqtt.should_auto_connect.return_value = False
    mock_serial.should_auto_connect.return_value = False

    mgr.load_settings()

    mock_mqtt.load_settings.assert_called_once()
    mock_serial.load_settings.assert_called_once()


def test_load_settings_auto_connects_only_when_declared(manager):
    mgr, mock_mqtt, mock_serial = manager
    mock_mqtt.should_auto_connect.return_value = True
    mock_serial.should_auto_connect.return_value = False

    mgr.load_settings()

    mock_mqtt.connect.assert_called_once()
    mock_serial.connect.assert_not_called()
