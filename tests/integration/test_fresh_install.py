# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief A fresh install through the real object graph — shipped config.py, no device_config.
## Modules are in place but unconfigured; the user sets every field via the menus.

import main as main_module
from ppc.contracts import FieldSample, TextSample


def _board(window):
    from ppc.ui.widgets.display_board import QtDisplayBoard
    return next(w for w in window.module_manager.get_plot_widgets()
                if isinstance(w, QtDisplayBoard))


def test_fresh_install_starts_unwired_and_survives_incoming_data(clean_settings, qtbot):
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager

    assert all(not fields for fields in manager._ui.get_subscriptions().values())
    manager._connectors.dataReady.emit({"t_act": 90.0, "boil": "HEATING", "time": 1.0})

    assert _board(window).get_fields() == []
    assert manager._wiring.get_available_filter_fields((FieldSample, TextSample)) == []


## @brief The way a new user gets a value on screen: "Add Filter..." over the live fields, then
## subscribe the board. min/max have no preset, so the bootstrap asks for them as free text —
## empty means unbounded.
def test_fresh_install_filter_added_from_live_fields_reaches_board(clean_settings, qtbot,
                                                                   monkeypatch):
    from ppc.managers import module_registry

    class FakeMultiSelect:
        def __init__(self, *a, **kw):
            pass

        def exec(self):
            return 1

        def get_selected(self):
            return ["t_act"]

    monkeypatch.setattr(module_registry, "MultiSelectDialog", FakeMultiSelect)
    monkeypatch.setattr(module_registry.QInputDialog, "getText", lambda *a, **kw: ("", True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (1, True))
    window = main_module.MainWindow()
    qtbot.addWidget(window)
    manager = window.module_manager
    manager._connectors.dataReady.emit({"t_act": 90.0, "time": 1.0})

    manager._registry._add_processor_instance("data_filter")
    _board(window).subscriptionChanged.emit(["t_act"])
    manager._connectors.dataReady.emit({"t_act": 250.0, "time": 2.0})

    assert _board(window)._value_labels["t_act"].text() == "250.00"  # unbounded, window 1
