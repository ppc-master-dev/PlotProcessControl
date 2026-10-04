# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Integration tests through the real object graph — no mocked Managers, no mocked
## MainWindow. Exercises exactly the layer unit tests can't: real Qt signal connections between
## ModuleManager and MainWindow, and real ModuleLoader-instantiated Connectors/Processors/UI
## elements wired through a real Wiring. This is the layer a Shiboken "No Wrapper found" crash
## (a Signal connected straight to an overloaded built-in Qt method) or a mocked-away wiring bug
## can hide in — every mock accepts any .connect() call unconditionally, a real Qt object doesn't.

import pytest
from ppc.platform.app_identity import app_settings
from ppc.config import CONNECTOR_DEFAULTS
from ppc.managers.module_manager import ModuleManager
import main as main_module


## @brief Wipe the (already test-isolated, see tests/conftest.py) QSettings store completely
## before each test, then pre-seed "modules/connectors" — the one key ModuleRegistry's
## check_first_run() gates on. Left empty, check_first_run() opens a real, modal
## ModuleSetupDialog and blocks on dialog.exec() waiting for interaction that never comes in a
## headless test run. Pre-seeding it simulates an already-configured install (what every test
## here actually wants), not a first run. A full-stack test touches every other domain's
## settings group too — clearing everything first is simpler and safer than enumerating each
## one by hand, and does not touch the developer's real
## ~/.config/PlotProcessControl/DiyPresso.ini (conftest.py already redirected QSettings'
## backing path to a throwaway directory for the whole test session).
@pytest.fixture
def clean_settings():
    s = app_settings()
    s.clear()
    s.setValue("modules/connectors", CONNECTOR_DEFAULTS)
    s.sync()
    yield s
    s.clear()


def test_real_module_manager_constructs_and_wires_without_mocks(clean_settings, qtbot):
    manager = ModuleManager()
    # UI_DEFAULTS: plot_t_act + display_board (both output_type None — pure sinks) + input_t_set.
    assert len(manager.get_plot_widgets()) == 2
    assert len(manager.get_input_widgets()) == 1
    menus = manager.collect_menus()
    assert len(menus) == 1


## @brief Reproduces a real class of bug found live in the running app, never by a test: a Qt
## Signal connected straight to an overloaded built-in method (e.g. QBoxLayout.addWidget) can
## fail at connect() time with "No Wrapper found" — invisible to any test that mocks MainWindow
## or ModuleManager away instead of exercising the real .connect() calls between them.
def test_live_add_plot_element_reaches_real_mainwindow_layout(clean_settings, qtbot):
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    before = window._plotLayout.count()

    window.module_manager._registry.uiElementAdded.emit("plot_t_act_2", "plot_t_act")

    assert window._plotLayout.count() == before + 1


def test_live_add_input_element_reaches_real_mainwindow_layout(clean_settings, qtbot):
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    before = window._numericLayout.count()  # includes the trailing addStretch()

    window.module_manager._registry.uiElementAdded.emit("input_t_set_2", "input_t_set")

    assert window._numericLayout.count() == before + 1


## @brief Toggles a live-active connector off then on again — exercises both
## connectorStatusWidgetRemoved and connectorStatusWidgetAdded through the real QStatusBar,
## the other connection in the app that had to be routed through a plain slot instead of a
## direct Signal-to-built-in-method connect() for the same reason as the plot/input layout above.
## @note Counts QLabel children rather than tracking one specific widget's identity — the
## removed widget is only actually destroyed once deleteLater()'s deferred event is processed
## (qtbot.wait() below), and a Shiboken-wrapped widget raises RuntimeError if touched afterward.
def test_live_toggle_connector_reaches_real_statusbar(clean_settings, qtbot):
    from PySide6.QtWidgets import QLabel

    window = main_module.MainWindow()
    qtbot.addWidget(window)
    before = len(window.statusBar().findChildren(QLabel))

    window.module_manager._registry.connectorToggled.emit("serial", False)
    qtbot.wait(10)
    assert len(window.statusBar().findChildren(QLabel)) == before - 1

    window.module_manager._registry.connectorToggled.emit("serial", True)
    qtbot.wait(10)
    assert len(window.statusBar().findChildren(QLabel)) == before


## @brief The setpoint round trip on the receive side, as an existing install meets it: an
## Input with no persisted subscription (never touched via its menu) and a Filter for the
## feedback tag added live. The device's echo must reach the Input's setpoint display without
## any Input reconfiguration — before, the Input stayed unwired until its tag was changed away
## and back.
def test_feedback_echo_reaches_input_through_live_added_filter(clean_settings, qtbot):
    clean_settings.setValue("data_filter_t_set/field", "t_set")
    clean_settings.setValue("data_filter_t_set/window", 1)
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager
    (input_widget,) = manager.get_input_widgets()

    manager._registry.processorAdded.emit("data_filter_t_set", "data_filter")
    manager._connectors.dataReady.emit({"t_set": 20.0, "time": 1.0})
    manager._connectors.dataReady.emit({"t_set": 90.0, "time": 2.0})

    assert input_widget._buffer.latest() == 90.0  # window=1: the echo, not a running mean


## @brief "Add Filter..." over live fields, end to end: one multi-selection creates one Filter
## per field, each processorAdded runs through the real ModuleManager live-add path, and a
## Display Board subscribed to those fields then shows every one of them — not just the one
## field the default Filter happened to cover.
def test_add_filters_from_live_fields_reach_display_board(clean_settings, qtbot, monkeypatch):
    from ppc.managers import module_registry
    from ppc.ui.widgets.display_board import QtDisplayBoard

    class FakeMultiSelect:
        def __init__(self, title, label, items, selected, parent=None, max_selected=None):
            assert items == ["p_brew", "r_lvl", "t_act"]

        def exec(self):
            return 1

        def get_selected(self):
            return ["p_brew", "r_lvl"]

    monkeypatch.setattr(module_registry, "MultiSelectDialog", FakeMultiSelect)
    monkeypatch.setattr(module_registry.QInputDialog, "getText", lambda *a, **kw: ("", True))
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble",
                        lambda *a, **kw: (0.0 if "min" in a[2] else 1000.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (1, True))
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager
    (board,) = [w for w in manager.get_plot_widgets() if isinstance(w, QtDisplayBoard)]
    manager._connectors.dataReady.emit({"t_act": 90.0, "r_lvl": 40.0, "p_brew": 9.0, "time": 1.0})

    manager._registry._add_processor_instance("data_filter")
    board.subscriptionChanged.emit(["t_act", "r_lvl", "p_brew"])
    manager._connectors.dataReady.emit({"t_act": 91.0, "r_lvl": 41.0, "p_brew": 9.5, "time": 2.0})

    assert set(board.get_fields()) == {"t_act", "r_lvl", "p_brew"}
    assert board._value_labels["p_brew"].text() == "9.50"


## @brief Found live: a second Plot added via "Add Plot..." got its own working menu, but titled
## "Plotmenu" exactly like the first — indistinguishable in the UI Widget menu.
def test_second_plot_added_via_registry_gets_distinguishable_menu(clean_settings, qtbot, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText", lambda *a, **kw: ("plot_2", True))
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager

    manager._registry._add_ui_element_instance("plot_t_act")

    (ppc_menu,) = manager.collect_menus()
    ui_menu = next(a.menu() for a in ppc_menu.actions() if a.text() == "UI Widget")
    titles = [a.text() for a in ui_menu.actions()]
    assert "plot_2" in titles


## @brief Found live: setting a plot axis via "Axes..." crashed save_settings() (combo data came
## back as plain str, not AxisMode) and nothing was persisted. Goes through the real dialog —
## only exec() is replaced — the real save path and a fresh MainWindow reading it back.
def test_plot_axis_settings_survive_restart_through_real_dialog(clean_settings, qtbot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    from ppc.ui.widgets.plot.axis_dialog import AxisMode, AxisSettings, AxisDialog
    from ppc.ui.widgets.plot.plot_controller import QtPlotTemplate

    def edit_and_accept(dialog):
        label, mode, _, _, delta = dialog._rows["t_act"]
        label.setText("Temperatur")
        mode.setCurrentIndex(mode.findData(AxisMode.MEAN))
        delta.setValue(4.0)
        return 1

    monkeypatch.setattr(AxisDialog, "exec", edit_and_accept)

    def plot_of(window):
        return next(p for p in window.module_manager.get_plot_widgets() if isinstance(p, QtPlotTemplate))

    window = main_module.MainWindow()
    qtbot.addWidget(window)
    window.module_manager._connectors.dataReady.emit({"t_act": 90.0, "time": 1.0})
    plot_of(window)._open_axis_dialog()

    restarted = main_module.MainWindow()
    qtbot.addWidget(restarted)
    plot = plot_of(restarted)
    restarted.module_manager._connectors.dataReady.emit({"t_act": 90.0, "time": 2.0})

    assert plot._axes["t_act"] == AxisSettings(AxisMode.MEAN, 0.0, 100.0, "Temperatur", 4.0)
    assert plot._view.getAxis('left').labelText == "Temperatur"
    item = plot._view.plotItem
    assert item is not None and item.vb is not None
    assert item.vb.viewRange()[1] == pytest.approx([85.7, 94.3])  # 90 ± 4, +3 %, rounded


## @brief Text path end to end, as DiyPresso sends it over MQTT: string fields arrive typed,
## Text Filters are added from the live field list, and the Display Board shows them next to a
## numeric field. A Plot subscribed to the same text field stays unwired instead of receiving
## strings, and a field that stops arriving (error cleared — the firmware drops it from the
## record) blanks after the staleness timeout.
def test_text_filters_reach_display_board_but_not_plot(clean_settings, qtbot, monkeypatch):
    from ppc.managers import module_registry
    from ppc.ui.widgets.display_board import QtDisplayBoard
    from ppc.ui.widgets.plot.plot_controller import QtPlotTemplate

    class FakeMultiSelect:
        def __init__(self, title, label, items, selected, parent=None, max_selected=None):
            assert items == ["boil", "boil_err", "t_act"]

        def exec(self):
            return 1

        def get_selected(self):
            return ["boil", "boil_err"]

    monkeypatch.setattr(module_registry, "MultiSelectDialog", FakeMultiSelect)
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (40, True))
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager
    (board,) = [w for w in manager.get_plot_widgets() if isinstance(w, QtDisplayBoard)]
    (plot,) = [w for w in manager.get_plot_widgets() if isinstance(w, QtPlotTemplate)]
    manager._connectors.dataReady.emit(
        {"t_act": 90.0, "boil": "HEATING", "boil_err": "OUT_OF_RANGE", "time": 1.0})

    manager._registry._add_processor_instance("text_filter")
    board.subscriptionChanged.emit(["t_act", "boil", "boil_err"])
    plot.subscriptionChanged.emit(["t_act", "boil"])
    clock = [0.0]
    board._clock = lambda: clock[0]
    manager._connectors.dataReady.emit(
        {"t_act": 91.0, "boil": "HEATING", "boil_err": "OUT_OF_RANGE", "time": 2.0})

    assert board._value_labels["boil"].text() == "HEATING"
    assert board._value_labels["boil_err"].text() == "OUT_OF_RANGE"
    assert board._value_labels["t_act"].text() != "—"
    assert "boil" not in plot.get_fields()

    clock[0] = 10.0
    manager._connectors.dataReady.emit({"t_act": 92.0, "boil": "READY", "time": 3.0})
    clock[0] = 20.0
    board._stale_timer.timeout.emit()

    assert board._value_labels["boil"].text() == "READY"
    assert board._value_labels["boil_err"].text() == "—"


## @brief Text Filter and the board's staleness timeout survive a restart: both are set through
## their real menu paths, then a fresh MainWindow reads them back from QSettings and the text
## field reaches the board again without any reconfiguration.
def test_text_filter_and_stale_timeout_survive_restart(clean_settings, qtbot, monkeypatch):
    from ppc.managers import module_registry
    from ppc.ui.widgets import display_board
    from ppc.ui.widgets.display_board import QtDisplayBoard

    class FakeMultiSelect:
        def __init__(self, *a, **kw):
            pass

        def exec(self):
            return 1

        def get_selected(self):
            return ["boil"]

    monkeypatch.setattr(module_registry, "MultiSelectDialog", FakeMultiSelect)
    # One QInputDialog class behind both modules — answer by dialog title, not by patch target.
    monkeypatch.setattr(display_board.QInputDialog, "getInt",
                        lambda *a, **kw: (30, True) if a[1] == "Stale After" else (5, True))

    def board_of(window):
        return next(w for w in window.module_manager.get_plot_widgets()
                    if isinstance(w, QtDisplayBoard))

    window = main_module.MainWindow()
    qtbot.addWidget(window)
    window.module_manager._connectors.dataReady.emit({"boil": "HEATING", "time": 1.0})
    window.module_manager._registry._add_processor_instance("text_filter")
    board_of(window).subscriptionChanged.emit(["boil"])
    board_of(window)._open_stale_dialog()

    restarted = main_module.MainWindow()
    qtbot.addWidget(restarted)
    board = board_of(restarted)
    restarted.module_manager._connectors.dataReady.emit({"boil": "HEATING", "time": 2.0})

    assert board._stale_after == 30
    assert board._value_labels["boil"].text() == "HEAT…"  # max_len 5 from the add dialog
