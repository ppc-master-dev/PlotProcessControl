# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleManager — outer Facade over Connector/Processing/UiElement managers.

import pytest
from unittest.mock import patch
from ppc.managers.module_manager import ModuleManager


def _submenu_titles(menu):
    return [act.menu().title() for act in menu.actions() if act.menu()]


@pytest.fixture
def manager(qtbot):
    with patch('ppc.managers.module_manager.ModuleRegistry') as MockRegistry, \
         patch('ppc.managers.module_manager.ConnectorManager') as MockConnectors, \
         patch('ppc.managers.module_manager.ProcessingManager') as MockProcessing, \
         patch('ppc.managers.module_manager.UiElementManager') as MockUi, \
         patch('ppc.managers.module_manager.Wiring') as MockWiring:
        mock_registry   = MockRegistry.return_value
        mock_connectors = MockConnectors.return_value
        mock_processing = MockProcessing.return_value
        mock_ui         = MockUi.return_value
        mock_wiring     = MockWiring.return_value
        mock_ui.get_elements.return_value = {}

        mgr = ModuleManager()
        yield mgr, mock_registry, mock_connectors, mock_processing, mock_ui, mock_wiring


# ── __init__ / _wire() ───────────────────────────────────────────────────────

def test_init_checks_first_run(manager):
    _, mock_registry, *_ = manager
    mock_registry.check_first_run.assert_called_once()


def test_wire_connects_data_ready_to_process(manager):
    _, _, mock_connectors, mock_processing, *_ = manager
    mock_connectors.dataReady.connect.assert_called_once_with(mock_processing.process)


def test_wire_resolves_wiring(manager):
    *_, mock_wiring = manager
    mock_wiring.resolve.assert_called_once()


def test_init_loads_connector_settings_after_wiring(manager):
    _, _, mock_connectors, *_ = manager
    mock_connectors.load_settings.assert_called_once()


def test_init_loads_processor_settings(manager):
    _, _, _, mock_processing, *_ = manager
    mock_processing.load_settings.assert_called_once()


def test_wire_gives_wiring_reference_to_elements_and_processors_that_want_it(qtbot):
    # Standalone (not the shared `manager` fixture) — needs get_processors()/get_elements()
    # populated before ModuleManager() runs _wire(), which happens at fixture-construction
    # time for `manager`, too late to override per-test.
    from unittest.mock import MagicMock
    with patch('ppc.managers.module_manager.ModuleRegistry'), \
         patch('ppc.managers.module_manager.ConnectorManager'), \
         patch('ppc.managers.module_manager.ProcessingManager') as MockProcessing, \
         patch('ppc.managers.module_manager.UiElementManager') as MockUi, \
         patch('ppc.managers.module_manager.Wiring') as MockWiring:
        mock_processing = MockProcessing.return_value
        mock_ui         = MockUi.return_value
        mock_wiring     = MockWiring.return_value

        data_filter = MagicMock()
        plot        = MagicMock()
        mock_processing.get_processors.return_value = [data_filter]
        mock_ui.get_elements.return_value = {"plot_t_act": plot}

        ModuleManager()

        data_filter.set_wiring.assert_called_once_with(mock_wiring)
        plot.set_wiring.assert_called_once_with(mock_wiring)


def test_wire_does_not_call_set_wiring_on_elements_without_it(qtbot):
    from unittest.mock import MagicMock
    with patch('ppc.managers.module_manager.ModuleRegistry'), \
         patch('ppc.managers.module_manager.ConnectorManager'), \
         patch('ppc.managers.module_manager.ProcessingManager') as MockProcessing, \
         patch('ppc.managers.module_manager.UiElementManager') as MockUi, \
         patch('ppc.managers.module_manager.Wiring'):
        mock_processing = MockProcessing.return_value
        mock_ui         = MockUi.return_value

        csv_writer = MagicMock(spec=["load_settings", "save_settings", "process"])
        mock_processing.get_processors.return_value = [csv_writer]
        mock_ui.get_elements.return_value = {}

        ModuleManager()  # must not raise despite csv_writer having no set_wiring


# ── delegation ────────────────────────────────────────────────────────────────

def test_open_delegates_to_connectors(manager):
    mgr, _, mock_connectors, *_ = manager
    mgr.open()
    mock_connectors.open.assert_called_once()


def test_close_delegates_to_connectors(manager):
    mgr, _, mock_connectors, *_ = manager
    mgr.close()
    mock_connectors.close.assert_called_once()


def test_send_delegates_to_connectors(manager):
    mgr, _, mock_connectors, *_ = manager
    mgr.send("t_set", 42.0)
    mock_connectors.send.assert_called_once_with("t_set", 42.0)


def test_get_plot_widgets_delegates_to_ui(manager):
    mgr, _, _, _, mock_ui, _ = manager
    mock_ui.get_plot_widgets.return_value = ["plot"]
    assert mgr.get_plot_widgets() == ["plot"]


def test_get_input_widgets_delegates_to_ui(manager):
    mgr, _, _, _, mock_ui, _ = manager
    mock_ui.get_input_widgets.return_value = ["input"]
    assert mgr.get_input_widgets() == ["input"]


def test_open_connector_config_delegates_to_connectors(manager):
    mgr, _, mock_connectors, *_ = manager
    mgr.open_connector_config(parent="p")
    mock_connectors.open_config_dialog.assert_called_once_with("p")


def test_contribute_to_statusbar_delegates_to_connectors(manager):
    mgr, _, mock_connectors, *_ = manager
    mgr.contribute_to_statusbar("bar")
    mock_connectors.contribute_to_statusbar.assert_called_once_with("bar")


# ── _on_tag_changed() ─────────────────────────────────────────────────────────

def test_on_tag_changed_updates_subscription_and_re_resolves(manager):
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()  # clear the resolve() call recorded during __init__

    mgr._on_tag_changed("input_t_set", "t_set")

    mock_ui.set_subscription.assert_called_once_with("input_t_set", "t_set")
    mock_ui.save_subscriptions.assert_called_once()
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


# ── _on_subscription_changed() ───────────────────────────────────────────────────

def test_on_subscription_changed_updates_subscriptions_and_re_resolves(manager):
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()  # clear the resolve() call recorded during __init__

    mgr._on_subscription_changed("display_board", ["t_act", "r_lvl"])

    mock_ui.set_subscriptions.assert_called_once_with("display_board", ["t_act", "r_lvl"])
    mock_ui.save_subscriptions.assert_called_once()
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


# ── _on_processor_config_changed() ───────────────────────────────────────────────

def test_processor_config_changed_saves_settings_and_re_resolves(manager):
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()  # clear the resolve() call recorded during __init__

    mgr._on_processor_config_changed()

    mock_processing.save_settings.assert_called_once()
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


# ── collect_menus() ───────────────────────────────────────────────────────────

def test_collect_menus_always_includes_registry_menu(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_registry, mock_connectors, mock_processing, mock_ui, _ = manager
    mock_connectors.collect_menus.return_value = []
    mock_processing.collect_menus.return_value = []
    mock_ui.collect_menus.return_value = []
    mock_registry.get_menu.return_value = QMenu("Modules")

    menus = mgr.collect_menus()

    assert len(menus) == 1
    assert "Modules" in _submenu_titles(menus[0])


def test_collect_menus_omits_controls_when_no_ui_menus(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_registry, mock_connectors, mock_processing, mock_ui, _ = manager
    mock_connectors.collect_menus.return_value = []
    mock_processing.collect_menus.return_value = []
    mock_ui.collect_menus.return_value = []
    mock_registry.get_menu.return_value = QMenu("Modules")

    menus = mgr.collect_menus()

    assert "Controls" not in _submenu_titles(menus[0])


def test_collect_menus_wraps_ui_menus_under_controls(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_registry, mock_connectors, mock_processing, mock_ui, _ = manager
    mock_connectors.collect_menus.return_value = []
    mock_processing.collect_menus.return_value = []
    mock_ui.collect_menus.return_value = [QMenu("InputWidget")]
    mock_registry.get_menu.return_value = QMenu("Modules")

    menus = mgr.collect_menus()

    assert "Controls" in _submenu_titles(menus[0])
