# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Facade over ConnectorManager and ProcessingManager.

from PySide6.QtCore import QObject, Signal

from ppc.core.connector_manager import ConnectorManager
from ppc.core.processing_manager import ProcessingManager


## @brief Outer facade. MainWindow only interacts with this class.
## Owns ConnectorManager (left of contract) and ProcessingManager (right of contract).
class ModuleManager(QObject):

    connectionStatus = Signal(str, bool)       ##< Forwarded from ConnectorManager.
    filterOutput     = Signal(str, float, float)  ##< Forwarded from ProcessingManager.

    def __init__(self, parent=None):
        super().__init__(parent)
        self._connectors  = ConnectorManager(parent=self)
        self._processing  = ProcessingManager(parent=self)
        self._wire()
        self._connectors.load_settings()

    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        self._connectors.connectionStatus.connect(self.connectionStatus)
        self._processing.filterOutput.connect(self.filterOutput)

    def connect(self):
        self._connectors.connect()

    def disconnect(self):
        self._connectors.disconnect()

    def send(self, tag: str, value: float):
        self._connectors.send(tag, value)

    ## @brief Open the configuration dialog for all active connectors.
    def open_connector_config(self, parent=None):
        self._connectors.open_config_dialog(parent)

    ## @brief Collect QMenu contributions from all active modules.
    def collect_menus(self) -> list:
        return self._connectors.collect_menus() + self._processing.collect_menus()

    ## @brief Add each connector's status widget to the given QStatusBar.
    def contribute_to_statusbar(self, statusbar) -> None:
        self._connectors.contribute_to_statusbar(statusbar)

    ## @brief Teardown hook — called before a connector is unloaded. Implement when T012b is active.
    def unload(self):
        pass
