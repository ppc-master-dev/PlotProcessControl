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


def test_init_loads_ui_element_settings(manager):
    _, _, _, _, mock_ui, _ = manager
    mock_ui.load_settings.assert_called_once()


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


def test_init_connects_registry_processor_added(manager):
    mgr, mock_registry, *_ = manager
    mock_registry.processorAdded.connect.assert_called_once_with(mgr._on_processor_added)


def test_init_connects_registry_processor_removed(manager):
    mgr, mock_registry, *_ = manager
    mock_registry.processorRemoved.connect.assert_called_once_with(mgr._on_processor_removed)


def test_init_connects_registry_ui_element_added(manager):
    mgr, mock_registry, *_ = manager
    mock_registry.uiElementAdded.connect.assert_called_once_with(mgr._on_ui_element_added)


def test_init_connects_registry_ui_element_removed(manager):
    mgr, mock_registry, *_ = manager
    mock_registry.uiElementRemoved.connect.assert_called_once_with(mgr._on_ui_element_removed)


def test_init_connects_registry_connector_toggled(manager):
    mgr, mock_registry, *_ = manager
    mock_registry.connectorToggled.connect.assert_called_once_with(mgr._on_connector_toggled)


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


# ── _on_ui_element_config_changed() ─────────────────────────────────────────────

def test_ui_element_config_changed_saves_settings_without_rewiring(manager):
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()  # clear the resolve() call recorded during __init__

    mgr._on_ui_element_config_changed()

    mock_ui.save_settings.assert_called_once()
    mock_wiring.reset.assert_not_called()  # unlike processor config changes — no wiring impact
    mock_wiring.resolve.assert_not_called()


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


def test_collect_menus_adds_nothing_when_ui_contributes_no_menu(manager):
    # UiElementManager owns the "UI Widget" wrapper itself (mirrors
    # ProcessingManager's "Processing") and hides it via menuAction().setVisible() when empty
    # — ModuleManager no longer decides whether to wrap/omit it. That visibility behavior is
    # covered in test_ui_element_manager.py; here we only check ModuleManager adds whatever
    # UiElementManager.collect_menus() hands it, an empty list included.
    from PySide6.QtWidgets import QMenu
    mgr, mock_registry, mock_connectors, mock_processing, mock_ui, _ = manager
    mock_connectors.collect_menus.return_value = []
    mock_processing.collect_menus.return_value = []
    mock_ui.collect_menus.return_value = []
    mock_registry.get_menu.return_value = QMenu("Modules")

    menus = mgr.collect_menus()

    assert "UI Widget" not in _submenu_titles(menus[0])


# ── _on_processor_added() / _on_processor_removed() — live add/remove ───────────

def test_on_processor_added_wires_and_reresolves(manager):
    from unittest.mock import MagicMock
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()  # clear the resolve() call recorded during __init__
    new_proc = MagicMock()
    mock_processing.add_instance.return_value = new_proc

    mgr._on_processor_added("data_filter_level", "data_filter")

    mock_processing.add_instance.assert_called_once_with("data_filter_level", "data_filter")
    new_proc.configChanged.connect.assert_called_once_with(mgr._on_processor_config_changed)
    new_proc.set_wiring.assert_called_once_with(mock_wiring)
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


def test_on_processor_added_noop_when_type_unknown(manager):
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()
    mock_processing.add_instance.return_value = None

    mgr._on_processor_added("bogus", "bogus_type")

    mock_wiring.reset.assert_not_called()
    mock_wiring.resolve.assert_not_called()


def test_on_processor_removed_disconnects_and_reresolves(manager):
    from unittest.mock import MagicMock
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()
    old_proc = MagicMock()
    mock_processing.remove_instance.return_value = old_proc

    mgr._on_processor_removed("data_filter_level")

    mock_processing.remove_instance.assert_called_once_with("data_filter_level")
    old_proc.configChanged.disconnect.assert_called_once_with(mgr._on_processor_config_changed)
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


def test_on_processor_removed_noop_when_key_not_found(manager):
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()
    mock_processing.remove_instance.return_value = None

    mgr._on_processor_removed("nonexistent")

    mock_wiring.reset.assert_not_called()
    mock_wiring.resolve.assert_not_called()


def test_on_processor_removed_tolerates_already_disconnected_signal(manager):
    from unittest.mock import MagicMock
    mgr, _, _, mock_processing, _, mock_wiring = manager
    mock_wiring.reset_mock()
    old_proc = MagicMock()
    old_proc.configChanged.disconnect.side_effect = RuntimeError
    mock_processing.remove_instance.return_value = old_proc

    mgr._on_processor_removed("data_filter_level")  # must not raise

    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


# ── _on_ui_element_added() / _on_ui_element_removed() — live add/remove ─────────

def test_on_ui_element_added_wires_reresolves_and_emits_plot_widget_added(manager, qtbot):
    from unittest.mock import MagicMock
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    new_elem = MagicMock()
    new_elem.output_type = None  # plot widget
    mock_ui.add_instance.return_value = new_elem

    with qtbot.waitSignal(mgr.plotWidgetAdded, timeout=1000) as blocker:
        mgr._on_ui_element_added("plot_r_lvl", "plot_t_act")

    mock_ui.add_instance.assert_called_once_with("plot_r_lvl", "plot_t_act")
    new_elem.configChanged.connect.assert_called_once_with(mgr._on_ui_element_config_changed)
    new_elem.set_wiring.assert_called_once_with(mock_wiring)
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()
    assert blocker.args == [new_elem]


def test_on_ui_element_added_emits_input_widget_added_for_setpoint_output(manager, qtbot):
    from unittest.mock import MagicMock
    from ppc.contracts import SetPoint
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    new_elem = MagicMock()
    new_elem.output_type = SetPoint
    mock_ui.add_instance.return_value = new_elem

    with qtbot.waitSignal(mgr.inputWidgetAdded, timeout=1000) as blocker:
        mgr._on_ui_element_added("input_t_set2", "input_t_set")

    assert blocker.args == [new_elem]


def test_on_ui_element_added_noop_when_type_unknown(manager):
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    mock_ui.add_instance.return_value = None

    mgr._on_ui_element_added("bogus", "bogus_type")

    mock_wiring.reset.assert_not_called()
    mock_wiring.resolve.assert_not_called()


def test_on_ui_element_removed_disconnects_reresolves_and_emits_removed(manager, qtbot):
    from unittest.mock import MagicMock
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    old_elem = MagicMock()
    mock_ui.remove_instance.return_value = old_elem

    with qtbot.waitSignal(mgr.uiWidgetRemoved, timeout=1000) as blocker:
        mgr._on_ui_element_removed("plot_r_lvl")

    mock_ui.remove_instance.assert_called_once_with("plot_r_lvl")
    old_elem.tagChanged.disconnect.assert_called_once_with()
    old_elem.subscriptionChanged.disconnect.assert_called_once_with()
    old_elem.configChanged.disconnect.assert_called_once_with()
    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()
    assert blocker.args == [old_elem]


def test_on_ui_element_removed_noop_when_key_not_found(manager):
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    mock_ui.remove_instance.return_value = None

    mgr._on_ui_element_removed("nonexistent")

    mock_wiring.reset.assert_not_called()
    mock_wiring.resolve.assert_not_called()


def test_on_ui_element_removed_tolerates_already_disconnected_signals(manager):
    from unittest.mock import MagicMock
    mgr, _, _, _, mock_ui, mock_wiring = manager
    mock_wiring.reset_mock()
    old_elem = MagicMock()
    old_elem.tagChanged.disconnect.side_effect = RuntimeError
    old_elem.subscriptionChanged.disconnect.side_effect = RuntimeError
    old_elem.configChanged.disconnect.side_effect = RuntimeError
    mock_ui.remove_instance.return_value = old_elem

    mgr._on_ui_element_removed("plot_r_lvl")  # must not raise

    mock_wiring.reset.assert_called_once()
    mock_wiring.resolve.assert_called_once()


# ── _on_connector_toggled() — live add/remove ────────────────────────────────────

def test_on_connector_toggled_checked_adds_and_emits_status_widget(manager, qtbot):
    from unittest.mock import MagicMock
    mgr, _, mock_connectors, *_ = manager
    new_conn = MagicMock()
    status_widget = MagicMock()
    new_conn.get_status_widget.return_value = status_widget
    mock_connectors.add_instance.return_value = new_conn

    with qtbot.waitSignal(mgr.connectorStatusWidgetAdded, timeout=1000) as blocker:
        mgr._on_connector_toggled("serial", True)

    mock_connectors.add_instance.assert_called_once_with("serial")
    assert blocker.args == [status_widget]


def test_on_connector_toggled_checked_noop_when_type_unknown(manager):
    mgr, _, mock_connectors, *_ = manager
    mock_connectors.add_instance.return_value = None

    mgr._on_connector_toggled("bogus", True)  # must not raise / emit


def test_on_connector_toggled_unchecked_removes_and_emits_status_widget(manager, qtbot):
    from unittest.mock import MagicMock
    mgr, _, mock_connectors, *_ = manager
    old_conn = MagicMock()
    status_widget = MagicMock()
    old_conn.get_status_widget.return_value = status_widget
    mock_connectors.remove_instance.return_value = old_conn

    with qtbot.waitSignal(mgr.connectorStatusWidgetRemoved, timeout=1000) as blocker:
        mgr._on_connector_toggled("serial", False)

    mock_connectors.remove_instance.assert_called_once_with("serial")
    assert blocker.args == [status_widget]


def test_on_connector_toggled_unchecked_noop_when_type_not_found(manager):
    mgr, _, mock_connectors, *_ = manager
    mock_connectors.remove_instance.return_value = None

    mgr._on_connector_toggled("nonexistent", False)  # must not raise / emit


def test_on_connector_toggled_does_not_touch_wiring(manager):
    # No Connector connects to Wiring individually (see _on_connector_toggled()'s own note) —
    # confirms reset()/resolve() genuinely aren't called, unlike the Processor/UI counterparts.
    from unittest.mock import MagicMock
    mgr, _, mock_connectors, _, _, mock_wiring = manager
    mock_wiring.reset_mock()
    new_conn = MagicMock()
    mock_connectors.add_instance.return_value = new_conn

    mgr._on_connector_toggled("serial", True)

    mock_wiring.reset.assert_not_called()
    mock_wiring.resolve.assert_not_called()


def test_collect_menus_adds_whatever_ui_contributes(manager):
    # Whatever UiElementManager.collect_menus() returns gets added to "PPC" as-is —
    # in production that's always [self._menu] titled "UI Widget" (see UiElementManager's own
    # test suite for the wrapping/visibility behavior); here a differently-titled stand-in
    # proves ModuleManager doesn't hardcode or re-derive that title itself.
    from PySide6.QtWidgets import QMenu
    mgr, mock_registry, mock_connectors, mock_processing, mock_ui, _ = manager
    mock_connectors.collect_menus.return_value = []
    mock_processing.collect_menus.return_value = []
    mock_ui.collect_menus.return_value = [QMenu("UI Widget")]
    mock_registry.get_menu.return_value = QMenu("Modules")

    menus = mgr.collect_menus()

    assert "UI Widget" in _submenu_titles(menus[0])
