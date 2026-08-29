# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleRegistry.

import pytest
from unittest.mock import patch
from ppc.managers.module_registry import ModuleRegistry
from ppc.platform.app_identity import app_settings


@pytest.fixture
def registry(qtbot):
    s = app_settings()
    s.remove("modules/connectors")
    s.remove("modules/processors")
    s.remove("modules/ui_elements")
    reg = ModuleRegistry()
    yield reg
    s.remove("modules/connectors")
    s.remove("modules/processors")
    s.remove("modules/ui_elements")


# ── check_first_run() ─────────────────────────────────────────────────────────

def test_check_first_run_skips_dialog_when_already_configured(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt"])
    with patch('ppc.managers.module_registry.ModuleSetupDialog') as mock_dialog:
        registry.check_first_run()
        mock_dialog.assert_not_called()


def test_check_first_run_writes_all_available_on_dialog_cancel(registry):
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None, "serial": None}, {"csv_writer": None},
                            {"plot_t_act": None}]), \
         patch('ppc.managers.module_registry.ModuleSetupDialog') as mock_dialog_cls:
        mock_dialog_cls.return_value.exec.return_value = False
        registry.check_first_run()

    s = app_settings()
    assert set(s.value("modules/connectors")) == {"mqtt", "serial"}
    assert set(s.value("modules/processors")) == {"csv_writer"}
    assert set(s.value("modules/ui_elements")) == {"plot_t_act"}


# ── get_menu() ─────────────────────────────────────────────────────────────────

def test_get_menu_includes_ui_elements_submenu(registry):
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"csv_writer": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()

    submenu_titles = [act.menu().title() for act in menu.actions() if act.menu()]
    assert "UI Elements" in submenu_titles


# ── _toggle() ──────────────────────────────────────────────────────────────────

def test_toggle_adds_key_when_checked(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt"])
    registry._toggle("modules/connectors", "serial", True)
    assert set(s.value("modules/connectors")) == {"mqtt", "serial"}


def test_toggle_removes_key_when_unchecked(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt", "serial"])
    registry._toggle("modules/connectors", "serial", False)
    assert s.value("modules/connectors") == ["mqtt"]
