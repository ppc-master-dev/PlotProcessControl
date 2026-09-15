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
    mock_mqtt.get_menu.return_value = None    # neutral default — real QMenu only where a
    mock_serial.get_menu.return_value = None  # test opts in, so _refresh_menu() (runs from
    # add_instance()/remove_instance() too, not just collect_menus()) never hands
    # PySide6's addMenu() something that isn't a real QMenu.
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

    mock_mqtt.open.assert_called_once()
    mock_serial.open.assert_not_called()


# ── collect_menus() — persistent "Connection" menu ───────────────────────────────

def test_collect_menus_returns_persistent_connection_menu(manager):
    mgr, *_ = manager
    menus = mgr.collect_menus()
    assert len(menus) == 1
    assert menus[0].title() == "Connection"
    assert menus[0].objectName() == "ppc_connection"


def test_collect_menus_hides_entry_when_no_connector_has_menu(manager):
    mgr, mock_mqtt, mock_serial = manager
    menus = mgr.collect_menus()  # both mocks default get_menu() to None
    assert menus[0].isEmpty()
    assert not menus[0].menuAction().isVisible()


def test_collect_menus_shows_entry_when_a_connector_has_menu(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_mqtt, mock_serial = manager
    mock_mqtt.get_menu.return_value = QMenu("MQTT")

    menus = mgr.collect_menus()

    assert menus[0].menuAction().isVisible()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "MQTT" in submenu_titles


# ── add_instance() / remove_instance() — live add/remove ────────────────────────

def test_add_instance_wires_signals_loads_settings_and_registers(manager):
    mgr, *_ = manager
    new_conn = MagicMock()
    new_conn.should_auto_connect.return_value = False
    new_conn.get_menu.return_value = None
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate',
               return_value=[new_conn]) as mock_instantiate:
        result = mgr.add_instance("serial2")

    args, _ = mock_instantiate.call_args
    assert args[0] == 'ppc.connectors'
    assert args[1] == ["serial2"]
    assert result is new_conn
    new_conn.dataReady.connect.assert_called_once_with(mgr.dataReady)
    new_conn.statusChanged.connect.assert_called_once_with(mgr.connectionStatus)
    new_conn.load_settings.assert_called_once()


def test_add_instance_auto_opens_when_declared(manager):
    mgr, *_ = manager
    new_conn = MagicMock()
    new_conn.should_auto_connect.return_value = True
    new_conn.get_menu.return_value = None
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate', return_value=[new_conn]):
        mgr.add_instance("mqtt2")
    new_conn.open.assert_called_once()


def test_add_instance_returns_none_for_unknown_type(manager):
    mgr, *_ = manager
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate', return_value=[]):
        result = mgr.add_instance("bogus")
    assert result is None


def test_add_instance_makes_new_connectors_menu_reachable_without_restart(manager):
    from PySide6.QtWidgets import QMenu
    mgr, *_ = manager
    new_conn = MagicMock()
    new_conn.should_auto_connect.return_value = False
    new_conn.get_menu.return_value = QMenu("Serial2")
    with patch('ppc.managers.connector_manager.ModuleLoader.instantiate', return_value=[new_conn]):
        mgr.add_instance("serial2")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Serial2" in submenu_titles


def test_remove_instance_closes_disconnects_and_drops_matching_type(manager):
    mgr, mock_mqtt, mock_serial = manager
    mock_mqtt._module_key   = "mqtt"
    mock_serial._module_key = "serial"

    result = mgr.remove_instance("mqtt")

    assert result is mock_mqtt
    mock_mqtt.close.assert_called_once()
    mock_mqtt.dataReady.disconnect.assert_called_once_with(mgr.dataReady)
    mock_mqtt.statusChanged.disconnect.assert_called_once_with(mgr.connectionStatus)


def test_remove_instance_returns_none_when_type_not_found(manager):
    mgr, mock_mqtt, mock_serial = manager
    mock_mqtt._module_key   = "mqtt"
    mock_serial._module_key = "serial"
    result = mgr.remove_instance("nonexistent")
    assert result is None


def test_remove_instance_drops_its_menu_without_restart(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_mqtt, _ = manager
    mock_mqtt._module_key = "mqtt"
    mock_mqtt.get_menu.return_value = QMenu("MQTT")

    mgr.remove_instance("mqtt")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "MQTT" not in submenu_titles
