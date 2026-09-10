# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all Connectors left of the internal dict contract.

from PySide6.QtCore import QObject, Signal
from ppc.platform.app_identity import app_settings, settings_list
from ppc.managers.module_loader import ModuleLoader
from ppc.config import CONNECTOR_DEFAULTS, CONNECTOR_CONFIG
from PySide6.QtWidgets import QMenu


## @brief Owns and manages all active Connectors.
## Aggregates dataReady and connectionStatus from each Connector and re-emits them.
## @ingroup managers
class ConnectorManager(QObject):

    dataReady        = Signal(dict)       ##< Aggregated from all connectors.
    connectionStatus = Signal(str, bool)  ##< Forwarded from each connector: (name, connected)

    ## @brief Instantiate the active connectors from QSettings (modules/connectors).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    def __init__(self, parent=None):
        super().__init__(parent)

        s = app_settings()
        active = settings_list(s, "modules/connectors", CONNECTOR_DEFAULTS)

        self._connectors = ModuleLoader.instantiate('ppc.connectors', active, CONNECTOR_CONFIG)

        for c in self._connectors:
            c.dataReady.connect(self.dataReady)
            c.statusChanged.connect(self.connectionStatus)

    ## @brief Load each connector's own persisted settings and auto-connect where declared.
    ## @note Side effect: a connector may open a connection from should_auto_connect(), i.e. calling
    ## load_settings() can implicitly open a network connection.
    def load_settings(self):
        s = app_settings()

        for c in self._connectors:
            c.load_settings(s)
            if c.should_auto_connect(s):
                c.open()

    ## @brief Open every active connector.
    def open(self):
        for c in self._connectors:
            c.open()

    ## @brief Close every active connector.
    def close(self):
        for c in self._connectors:
            c.close()

    ## @brief Dispatch a tag/value pair to the connector(s) that declared interest in that tag.
    def send(self, tag: str, value: float):
        for c in self._connectors:
            if c.accepts_tag(tag):
                c.send(tag, value)

    ## @brief Open every active connector's configuration dialog.
    def open_config_dialog(self, parent=None):
        for c in self._connectors:
            c.open_config_dialog(parent)

    ## @brief Wrap each connector's QMenu under a parent "Connection" menu.
    ## @return [] if no connector contributed a menu, to avoid an empty menu bar entry.
    def collect_menus(self) -> list:
        parent = QMenu("Connection")
        parent.setObjectName("ppc_connection")
        for c in self._connectors:
            m = c.get_menu()
            if m is not None:
                parent.addMenu(m)
        return [parent] if not parent.isEmpty() else []

    ## @brief Add each connector's status QLabel as a permanent widget on the given statusbar.
    def contribute_to_statusbar(self, statusbar) -> None:
        for c in self._connectors:
            w = c.get_status_widget()
            if w is not None:
                statusbar.addPermanentWidget(w)
