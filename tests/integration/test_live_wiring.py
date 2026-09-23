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
