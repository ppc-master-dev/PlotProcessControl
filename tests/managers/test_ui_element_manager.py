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
    from ppc.platform.app_identity import app_settings
    app_settings().remove("ui/subscriptions")

    mock_plot  = _make_plot_mock()
    mock_input = _make_input_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={
                   "plot_t_act":  lambda **kw: mock_plot,
                   "input_t_set": lambda **kw: mock_input,
               }):
        mgr = UiElementManager()
        yield mgr, mock_plot, mock_input

    app_settings().remove("ui/subscriptions")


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

def test_get_subscriptions_returns_declared_fields(manager):
    mgr, _, _ = manager
    subs = mgr.get_subscriptions()
    assert subs.get("plot_t_act") == ["t_act", "r_lvl"]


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


# ── set_subscription() / save_subscriptions() — runtime vs. persistence split ──

def test_set_subscription_updates_runtime_without_persisting(manager):
    from ppc.platform.app_identity import app_settings
    mgr, _, _ = manager

    mgr.set_subscription("plot_t_act", "t_set")

    assert mgr.get_subscriptions()["plot_t_act"] == ["t_set"]
    s = app_settings()
    assert not s.contains("ui/subscriptions/plot_t_act")


def test_save_subscriptions_persists_to_qsettings(manager):
    from ppc.platform.app_identity import app_settings
    from ppc.platform.app_identity import settings_list
    mgr, _, _ = manager
    mgr.set_subscription("plot_t_act", "t_set")

    mgr.save_subscriptions(app_settings())

    s = app_settings()
    assert settings_list(s, "ui/subscriptions/plot_t_act", []) == ["t_set"]
    s.remove("ui/subscriptions")


# ── QSettings read-back on init ─────────────────────────────────────────────────

def test_init_loads_persisted_subscription_over_config_default(qtbot):
    from ppc.platform.app_identity import app_settings
    from ppc.contracts import SetPoint

    s = app_settings()
    s.setValue("ui/subscriptions/plot_t_act", ["t_set"])   # override the config.py default

    mock_plot  = MagicMock(); mock_plot.output_type  = None
    mock_input = MagicMock(); mock_input.output_type = SetPoint

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={
                   "plot_t_act":  lambda **kw: mock_plot,
                   "input_t_set": lambda **kw: mock_input,
               }):
        mgr = UiElementManager()

    assert mgr.get_subscriptions()["plot_t_act"] == ["t_set"]
    app_settings().remove("ui/subscriptions")


# ── set_subscriptions() — multi-field counterpart to set_subscription() ─────────

def test_set_subscriptions_replaces_field_list(manager):
    mgr, _, _ = manager
    mgr.set_subscriptions("plot_t_act", ["t_act", "r_lvl"])
    assert mgr.get_subscriptions()["plot_t_act"] == ["t_act", "r_lvl"]


def test_set_subscriptions_does_not_persist(manager):
    from ppc.platform.app_identity import app_settings
    mgr, _, _ = manager
    mgr.set_subscriptions("plot_t_act", ["t_act", "r_lvl"])
    s = app_settings()
    assert not s.contains("ui/subscriptions/plot_t_act")
