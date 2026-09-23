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
    m.get_menu.return_value = None  # neutral default — real QMenu only where a test opts in
    # (test_collect_menus_includes_elements_with_get_menu), so _refresh_menu() (runs from
    # add_instance()/remove_instance() too, not just collect_menus()) never hands PySide6's
    # addMenu() something that isn't a real QMenu.
    return m


def _make_input_mock():
    m = MagicMock()
    m.output_type = SetPoint
    m.capability  = "inout"
    m.get_menu.return_value = None
    return m


@pytest.fixture
def manager(qtbot):
    from ppc.platform.app_identity import app_settings
    s = app_settings()
    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")  # T123: __init__ seeds+persists UI_DEFAULTS if absent

    mock_plot  = _make_plot_mock()
    mock_input = _make_input_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={
                   "plot_t_act":  lambda **kw: mock_plot,
                   "input_t_set": lambda **kw: mock_input,
               }):
        mgr = UiElementManager()
        yield mgr, mock_plot, mock_input

    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")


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


## @note Regression guard: input_t_set has no static UI_CONFIG "subscribe" default, so
## before the fix __init__ never even checked QSettings for its persisted subscription — a
## feedback tag change made live via QtInputTemplate's "Set Feedback Tag..." dialog
## (set_subscriptions() + save_subscriptions()) was silently forgotten on the next start.
def test_init_reloads_persisted_subscription_for_a_type_with_no_static_default(qtbot):
    from ppc.platform.app_identity import app_settings
    s = app_settings()
    s.remove("ui_elements/instances")
    s.setValue("ui/subscriptions/input_t_set", ["r_set"])

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act":  lambda **kw: _make_plot_mock(),
                              "input_t_set": lambda **kw: _make_input_mock(),
                              "display_board": lambda **kw: MagicMock()}):
        mgr = UiElementManager()

    assert mgr.get_subscriptions()["input_t_set"] == ["r_set"]
    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")


## @note An Input's feedback tag is its subscription — without this fallback it stayed unwired
## until its tag was changed away and back, since no UI_CONFIG "subscribe" exists for it.
def test_init_subscribes_element_without_static_default_to_its_own_field(qtbot):
    from ppc.platform.app_identity import app_settings
    s = app_settings()
    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")
    mock_input = _make_input_mock()
    mock_input.get_field.return_value = "t_set"

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act":  lambda **kw: _make_plot_mock(),
                              "input_t_set": lambda **kw: mock_input,
                              "display_board": lambda **kw: MagicMock()}):
        mgr = UiElementManager()

    assert mgr.get_subscriptions()["input_t_set"] == ["t_set"]
    s.remove("ui_elements/instances")


def test_element_without_field_gets_no_subscription(qtbot):
    from ppc.platform.app_identity import app_settings
    s = app_settings()
    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")
    mock_input = _make_input_mock()
    mock_input.get_field.return_value = None

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act":  lambda **kw: _make_plot_mock(),
                              "input_t_set": lambda **kw: mock_input,
                              "display_board": lambda **kw: MagicMock()}):
        mgr = UiElementManager()

    assert "input_t_set" not in mgr.get_subscriptions()
    s.remove("ui_elements/instances")


# ── get_elements() ──────────────────────────────────────────────────────────────

def test_get_elements_keyed_by_config_key(manager):
    mgr, mock_plot, mock_input = manager
    elements = mgr.get_elements()
    assert elements["plot_t_act"]  is mock_plot
    assert elements["input_t_set"] is mock_input


# ── collect_menus() ─────────────────────────────────────────────────────────────

def test_collect_menus_includes_elements_with_get_menu(manager):
    # collect_menus() returns the persistent "UI Widget" wrapper (mirrors
    # ProcessingManager's "Processing"), with each contributing element's menu nested inside
    # it, not a flat list of the elements' own menus.
    from PySide6.QtWidgets import QMenu
    mgr, mock_plot, mock_input = manager
    mock_menu = QMenu("Plot")
    mock_plot.get_menu.return_value = mock_menu
    mock_input.get_menu.return_value = None

    menus = mgr.collect_menus()

    assert len(menus) == 1
    assert menus[0].title() == "UI Widget"
    assert menus[0].menuAction().isVisible()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Plot" in submenu_titles


def test_collect_menus_hides_ui_widget_entry_when_no_element_has_menu(manager):
    mgr, mock_plot, mock_input = manager
    mock_plot.get_menu.return_value = None
    mock_input.get_menu.return_value = None

    menus = mgr.collect_menus()

    assert len(menus) == 1
    assert menus[0].isEmpty()
    assert not menus[0].menuAction().isVisible()


# ── set_subscriptions() / save_subscriptions() — runtime vs. persistence split ──

def test_set_subscriptions_updates_runtime_without_persisting(manager):
    from ppc.platform.app_identity import app_settings
    mgr, _, _ = manager

    mgr.set_subscriptions("plot_t_act", ["t_set"])

    assert mgr.get_subscriptions()["plot_t_act"] == ["t_set"]
    s = app_settings()
    assert not s.contains("ui/subscriptions/plot_t_act")


def test_save_subscriptions_persists_to_qsettings(manager):
    from ppc.platform.app_identity import app_settings
    from ppc.platform.app_identity import settings_list
    mgr, _, _ = manager
    mgr.set_subscriptions("plot_t_act", ["t_set"])

    mgr.save_subscriptions(app_settings())

    s = app_settings()
    assert settings_list(s, "ui/subscriptions/plot_t_act", []) == ["t_set"]
    s.remove("ui/subscriptions")


# ── QSettings read-back on init ─────────────────────────────────────────────────

def test_init_loads_persisted_subscription_over_config_default(qtbot):
    from ppc.platform.app_identity import app_settings
    from ppc.contracts import SetPoint

    s = app_settings()
    s.remove("ui_elements/instances")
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
    app_settings().remove("ui_elements/instances")


# ── set_subscriptions() — multi-field ─────────────────────────────────────────────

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


# ── multi-instance construction (T123) ───────────────────────────────────────────

def test_init_seeds_and_persists_ui_defaults_when_nothing_persisted(qtbot):
    from ppc.platform.app_identity import app_settings, read_instances
    from ppc.config import UI_DEFAULTS
    s = app_settings()
    s.remove("ui_elements/instances")
    s.remove("modules/ui_elements")

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: MagicMock(),
                              "input_t_set": lambda **kw: MagicMock(),
                              "display_board": lambda **kw: MagicMock()}):
        UiElementManager()

    assert read_instances(s, "ui_elements/instances") == [{"key": t, "type": t} for t in UI_DEFAULTS]
    s.remove("ui_elements/instances")


def test_init_migrates_legacy_flat_ui_elements_list(qtbot):
    # Pre-T123 installs persisted a flat "modules/ui_elements" type list, no "ui_elements/
    # instances" array yet. Not migrated by an explicit script (same call T089 made for
    # Processors) — picked up lazily as the seed the first time __init__ finds no instances.
    from ppc.platform.app_identity import app_settings, read_instances
    s = app_settings()
    s.remove("ui_elements/instances")
    s.setValue("modules/ui_elements", ["plot_t_act"])  # display_board/input_t_set were unchecked

    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: MagicMock(),
                              "input_t_set": lambda **kw: MagicMock(),
                              "display_board": lambda **kw: MagicMock()}):
        UiElementManager()

    assert read_instances(s, "ui_elements/instances") == [{"key": "plot_t_act", "type": "plot_t_act"}]
    s.remove("ui_elements/instances")
    s.remove("modules/ui_elements")


# ── add_instance() / remove_instance() — live add/remove ────────────────────────

def test_add_instance_registers_and_returns_new_element(manager):
    mgr, *_ = manager
    new_plot = _make_plot_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: new_plot}):
        result = mgr.add_instance("plot_r_lvl", "plot_t_act")

    assert result is new_plot
    assert mgr.get_elements()["plot_r_lvl"] is new_plot


def test_add_instance_seeds_subscription_from_type_default(manager):
    mgr, *_ = manager
    new_plot = _make_plot_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: new_plot}):
        mgr.add_instance("plot_r_lvl", "plot_t_act")

    assert mgr.get_subscriptions()["plot_r_lvl"] == ["t_act", "r_lvl"]  # UI_CONFIG default


def test_add_instance_returns_none_for_unknown_type(manager):
    mgr, *_ = manager
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available', return_value={}):
        result = mgr.add_instance("bogus", "bogus_type")

    assert result is None
    assert "bogus" not in mgr.get_elements()


def test_add_instance_makes_new_elements_menu_reachable_without_restart(manager):
    from PySide6.QtWidgets import QMenu
    mgr, *_ = manager
    new_plot = _make_plot_mock()
    new_plot.get_menu.return_value = QMenu("Plot (r_lvl)")
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: new_plot}):
        mgr.add_instance("plot_r_lvl", "plot_t_act")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Plot (r_lvl)" in submenu_titles


def test_remove_instance_drops_element_and_subscription(manager):
    mgr, mock_plot, _ = manager
    mgr.set_subscriptions("plot_t_act", ["t_set"])

    result = mgr.remove_instance("plot_t_act")

    assert result is mock_plot
    assert "plot_t_act" not in mgr.get_elements()
    assert "plot_t_act" not in mgr.get_subscriptions()


def test_remove_instance_returns_none_when_key_not_found(manager):
    mgr, mock_plot, mock_input = manager
    result = mgr.remove_instance("nonexistent")
    assert result is None
    assert mgr.get_elements() == {"plot_t_act": mock_plot, "input_t_set": mock_input}


def test_remove_instance_drops_its_menu_without_restart(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_plot, _ = manager
    mock_plot.get_menu.return_value = QMenu("Plot (t_act)")

    mgr.remove_instance("plot_t_act")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Plot (t_act)" not in submenu_titles


# ── load_settings() / save_settings() ────────────────────────────────────────────

def test_load_settings_calls_load_settings_on_every_element(manager):
    mgr, mock_plot, mock_input = manager
    mgr.load_settings()
    mock_plot.load_settings.assert_called_once()
    mock_input.load_settings.assert_called_once()


def test_save_settings_calls_save_settings_on_every_element(manager):
    mgr, mock_plot, mock_input = manager
    mgr.save_settings()
    mock_plot.save_settings.assert_called_once()
    mock_input.save_settings.assert_called_once()


def test_add_instance_tags_module_key_and_type(manager):
    mgr, *_ = manager
    new_plot = _make_plot_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: new_plot}):
        mgr.add_instance("plot_r_lvl", "plot_t_act")

    assert new_plot._module_key == "plot_r_lvl"
    assert new_plot._module_type == "plot_t_act"


def test_add_instance_calls_load_settings(manager):
    mgr, *_ = manager
    new_plot = _make_plot_mock()
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: new_plot}):
        mgr.add_instance("plot_r_lvl", "plot_t_act")

    new_plot.load_settings.assert_called_once()


def test_multiple_instances_of_same_type_get_independent_subscriptions(qtbot):
    from ppc.platform.app_identity import app_settings, write_instances
    s = app_settings()
    s.remove("ui/subscriptions")
    write_instances(s, "ui_elements/instances",
                     [{"key": "plot_t_act", "type": "plot_t_act"},
                      {"key": "plot_r_lvl", "type": "plot_t_act"}])
    s.setValue("ui/subscriptions/plot_r_lvl", ["r_lvl"])  # override for the second instance only

    mock_a = _make_plot_mock()
    mock_b = _make_plot_mock()
    created = iter([mock_a, mock_b])
    with patch('ppc.managers.ui_element_manager.ModuleLoader.available',
               return_value={"plot_t_act": lambda **kw: next(created)}):
        mgr = UiElementManager()

    assert mgr.get_elements()["plot_t_act"] is mock_a
    assert mgr.get_elements()["plot_r_lvl"] is mock_b
    assert mgr.get_subscriptions()["plot_t_act"] == ["t_act", "r_lvl"]  # UI_CONFIG default, unoverridden
    assert mgr.get_subscriptions()["plot_r_lvl"] == ["r_lvl"]           # persisted override
    s.remove("ui/subscriptions")
    s.remove("ui_elements/instances")
