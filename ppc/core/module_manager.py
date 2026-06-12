# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Facade over ConnectorManager and ProcessingManager.

from PySide6.QtCore import QObject, Signal

from ppc.core.connector_manager import ConnectorManager
from ppc.core.processing_manager import ProcessingManager
from ppc.core.module_registry import ModuleRegistry
from ppc.ui.widgets.plot import PlotTemplate
from ppc.ui.widgets.input import InputTemplate


## @brief Outer facade. MainWindow only interacts with this class.
## Owns ConnectorManager (left of contract) and ProcessingManager (right of contract).
class ModuleManager(QObject):

    connectionStatus = Signal(str, bool)          ##< Forwarded from ConnectorManager.
    filterOutput     = Signal(str, float, float)  ##< Forwarded from ProcessingManager.

    def __init__(self, parent=None):
        super().__init__(parent)
        self._registry = ModuleRegistry(parent=self)
        self._registry.check_first_run()
        self._connectors  = ConnectorManager(parent=self)
        self._processing  = ProcessingManager(parent=self)
        self._plot_widgets  = self._build_plot_widgets()
        self._input_widgets = self._build_input_widgets()
        self._wire()
        self._connectors.load_settings()

    def _build_plot_widgets(self) -> list:
        return [PlotTemplate(["t_act"])]

    def _build_input_widgets(self) -> list:
        w = InputTemplate()
        w.setName("Temperature")
        w.setBoundaries(0.0, 130.0)
        w.setTag("t_set")
        return [w]

    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        self._connectors.connectionStatus.connect(self.connectionStatus)
        self._processing.filterOutput.connect(self.filterOutput)
        for w in self._plot_widgets:
            self._processing.filterOutput.connect(w.replot)
        for w in self._input_widgets:
            w.valueOutput.connect(self.send)

    def connect(self):
        self._connectors.connect()

    def disconnect(self):
        self._connectors.disconnect()

    def send(self, tag: str, value: float):
        self._connectors.send(tag, value)

    ## @brief Open the configuration dialog for all active connectors.
    def open_connector_config(self, parent=None):
        self._connectors.open_config_dialog(parent)

    def get_plot_widgets(self) -> list:
        return self._plot_widgets

    def get_input_widgets(self) -> list:
        return self._input_widgets

    ## @brief Collect QMenu contributions from all active modules.
    def collect_menus(self) -> list:
        menus = [self._registry.get_menu()]
        menus += self._connectors.collect_menus() + self._processing.collect_menus()
        for w in self._plot_widgets:
            if hasattr(w, 'get_menu') and (m := w.get_menu()) is not None:
                menus.append(m)
        return menus

    ## @brief Add each connector's status widget to the given QStatusBar.
    def contribute_to_statusbar(self, statusbar) -> None:
        self._connectors.contribute_to_statusbar(statusbar)

    ## @brief Teardown hook — called before a connector is unloaded. Implement when T012b is active.
    def unload(self):
        pass
