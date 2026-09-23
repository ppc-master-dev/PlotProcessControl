# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for the Connector ABC's shared helpers.

import pytest
from ppc.connectors.abc.connector import Connector
from ppc.platform.app_identity import app_settings


class _FakeConnector(Connector):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls: list[str] = []

    def open(self) -> None:
        self.calls.append("open")

    def close(self) -> None:
        self.calls.append("close")

    def open_config_dialog(self, parent=None) -> bool:
        return False


@pytest.fixture
def connector(qtbot):
    return _FakeConnector(name="Test")


def test_settings_int_returns_default_when_key_missing():
    s = app_settings()
    s.remove("test/settings_int")
    assert Connector._settings_int(s, "test/settings_int", 1883) == 1883


## @note Simulates an INI-backed QSettings store, where everything round-trips as str —
## the actual fallback path _settings_int() exists to handle.
def test_settings_int_coerces_bare_str_from_qsettings():
    s = app_settings()
    s.setValue("test/settings_int", "8883")
    assert Connector._settings_int(s, "test/settings_int", 1883) == 8883
    s.remove("test/settings_int")


def test_settings_int_passes_through_real_int():
    s = app_settings()
    s.setValue("test/settings_int", 8883)
    assert Connector._settings_int(s, "test/settings_int", 1883) == 8883
    s.remove("test/settings_int")


# ── get_menu() Connect/Disconnect enabled-state sync ────────────────────────────

def _actions_by_text(menu):
    return {a.text(): a for a in menu.actions()}


## @note get_menu()'s QMenu has no Qt parent (QMenu(self._name) — a str title, not a parent
## widget) until the app hangs it in the menu bar. A test must keep its own reference to the
## menu, or Python garbage-collects it, which takes its child QActions down with it (Qt
## parent/child lifecycle) — the extracted QAction references would then point at deleted
## C++ objects.
def test_menu_initial_state_connect_enabled_disconnect_disabled(connector):
    menu = connector.get_menu()
    actions = _actions_by_text(menu)
    assert actions["Connect"].isEnabled() is True
    assert actions["Disconnect"].isEnabled() is False
    assert actions["Reconnect"].isEnabled() is False


def test_menu_syncs_when_status_changes_to_connected(connector):
    menu = connector.get_menu()
    actions = _actions_by_text(menu)
    connector.statusChanged.emit("Test", True)
    assert actions["Connect"].isEnabled() is False
    assert actions["Disconnect"].isEnabled() is True
    assert actions["Reconnect"].isEnabled() is True


def test_menu_syncs_back_when_status_changes_to_disconnected(connector):
    menu = connector.get_menu()
    actions = _actions_by_text(menu)
    connector.statusChanged.emit("Test", True)
    connector.statusChanged.emit("Test", False)
    assert actions["Connect"].isEnabled() is True
    assert actions["Disconnect"].isEnabled() is False
    assert actions["Reconnect"].isEnabled() is False


## @note Guards against a statusChanged emission arriving before get_menu() was ever called
## (e.g. an early auto-connect) — must not raise just because there's no menu yet to sync.
def test_status_changed_before_get_menu_does_not_raise(connector):
    connector.statusChanged.emit("Test", True)


# ── accepts_tag() ────────────────────────────────────────────────────────────────

def test_accepts_tag_true_for_any_tag_when_send_tags_is_none(connector):
    assert connector._send_tags is None
    assert connector.accepts_tag("anything") is True


def test_accepts_tag_true_for_declared_tag(connector):
    connector._send_tags = ["t_set"]
    assert connector.accepts_tag("t_set") is True


def test_accepts_tag_false_for_undeclared_tag(connector):
    connector._send_tags = ["t_set"]
    assert connector.accepts_tag("other_tag") is False


def test_reconnect_closes_before_opening(connector):
    menu = connector.get_menu()
    connector.statusChanged.emit("Test", True)
    _actions_by_text(menu)["Reconnect"].trigger()
    assert connector.calls == ["close", "open"]
