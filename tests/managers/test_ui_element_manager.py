# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for UiElementManager.

import pytest
from unittest.mock import MagicMock, patch
from ppc.managers.ui_element_manager import UiElementManager
from ppc.contracts import SetPoint


def _make_plot_mock():
    m = MagicMock()
    m.output_type = None
    m.capability  = "in"
    return m


def _make_input_mock():
    m = MagicMock()
    m.output_type = SetPoint
    m.capability  = "inout"
    return m


@pytest.fixture
def manager(qtbot):
    from PySide6.QtCore import QSettings
    from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
    QSettings(QSETTINGS_ORG, QSETTINGS_APP).remove("ui/subscriptions")

    mock_plot  = _make_plot_mock()
    mock_input = _make_input_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={
                   "plot_t_act":  lambda **kw: mock_plot,
                   "input_t_set": lambda **kw: mock_input,
               }):
        mgr = UiElementManager()
        yield mgr, mock_plot, mock_input

    QSettings(QSETTINGS_ORG, QSETTINGS_APP).remove("ui/subscriptions")


# ── get_plot_widgets() ──────────────────────────────────────────────────────────

def test_get_plot_widgets_returns_sink_elements(manager):
    mgr, mock_plot, mock_input = manager
    assert mock_plot in mgr.get_plot_widgets()
    assert mock_input not in mgr.get_plot_widgets()


# ── get_input_widgets() ─────────────────────────────────────────────────────────

def test_get_input_widgets_returns_setpoint_elements(manager):
    mgr, mock_plot, mock_input = manager
    assert mock_input in mgr.get_input_widgets()
    assert mock_plot not in mgr.get_input_widgets()


# ── get_subscriptions() ─────────────────────────────────────────────────────────

def test_get_subscriptions_returns_declared_field(manager):
    mgr, _, _ = manager
    subs = mgr.get_subscriptions()
    assert subs.get("plot_t_act") == "t_act"


def test_get_subscriptions_excludes_elements_without_subscribe(manager):
    mgr, _, _ = manager
    assert "input_t_set" not in mgr.get_subscriptions()


# ── get_elements() ──────────────────────────────────────────────────────────────

def test_get_elements_keyed_by_config_key(manager):
    mgr, mock_plot, mock_input = manager
    elements = mgr.get_elements()
    assert elements["plot_t_act"]  is mock_plot
    assert elements["input_t_set"] is mock_input


# ── collect_menus() ─────────────────────────────────────────────────────────────

def test_collect_menus_includes_elements_with_get_menu(manager):
    mgr, mock_plot, mock_input = manager
    mock_menu = MagicMock()
    mock_plot.get_menu.return_value = mock_menu
    mock_input.get_menu.return_value = None
    assert mock_menu in mgr.collect_menus()


# ── update_subscription() — write-back ─────────────────────────────────────────

def test_update_subscription_persists_to_qsettings(manager):
    from PySide6.QtCore import QSettings
    from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
    mgr, _, _ = manager

    mgr.update_subscription("plot_t_act", "t_set")

    s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
    s.beginGroup("ui/subscriptions")
    assert s.value("plot_t_act") == "t_set"
    s.endGroup()
    s.remove("ui/subscriptions")


def test_update_subscription_reflected_in_get_subscriptions(manager):
    from PySide6.QtCore import QSettings
    from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
    mgr, _, _ = manager
    mgr.update_subscription("plot_t_act", "pressure")
    assert mgr.get_subscriptions()["plot_t_act"] == "pressure"
    QSettings(QSETTINGS_ORG, QSETTINGS_APP).remove("ui/subscriptions")


# ── QSettings read-back on init ─────────────────────────────────────────────────

def test_init_loads_persisted_subscription_over_config_default(qtbot):
    from PySide6.QtCore import QSettings
    from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
    from ppc.contracts import SetPoint

    s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
    s.beginGroup("ui/subscriptions")
    s.setValue("plot_t_act", "t_set")   # override the config.py default ("t_act")
    s.endGroup()

    mock_plot  = MagicMock(); mock_plot.output_type  = None
    mock_input = MagicMock(); mock_input.output_type = SetPoint

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={
                   "plot_t_act":  lambda **kw: mock_plot,
                   "input_t_set": lambda **kw: mock_input,
               }):
        mgr = UiElementManager()

    assert mgr.get_subscriptions()["plot_t_act"] == "t_set"
    QSettings(QSETTINGS_ORG, QSETTINGS_APP).remove("ui/subscriptions")
