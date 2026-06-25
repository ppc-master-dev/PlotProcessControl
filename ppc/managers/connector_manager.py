# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all Connectors left of the internal dict contract.

from PySide6.QtCore import QObject, Signal, QSettings
from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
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

        s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
        active = s.value("modules/connectors", CONNECTOR_DEFAULTS)
        if isinstance(active, str):
            active = [active]

        self._connectors = ModuleLoader.instantiate('ppc.connectors', active, CONNECTOR_CONFIG)

        for c in self._connectors:
            c.dataReady.connect(self.dataReady)
            c.statusChanged.connect(self.connectionStatus)

    ## @brief Push QSettings values into each connector, dispatched by connector name.
    ## @note Side effect: auto-connects MQTT if "mqtt/broker" exists in QSettings, i.e. calling
    ## load_settings() can implicitly open a network connection.
    def load_settings(self):
        s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)

        for c in self._connectors:
            if c._name == "MQTT":
                s.beginGroup("mqtt")
                c.set_settings(
                    broker=s.value("broker", "127.0.0.1"),
                    port=int(s.value("port", 1883)),
                    topic=s.value("topic", "diyPressoOne"),
                    keep_alive_time=int(s.value("keep_alive", 60)),
                )
                s.endGroup()

            elif c._name == "Serial":
                s.beginGroup("serial")
                c.set_settings(
                    port=s.value("port", "/dev/ttyACM0"),
                    baudrate=int(s.value("baudrate", 115200)),
                )
                s.endGroup()

        if s.contains("mqtt/broker"):
            mqtt = next((c for c in self._connectors if c._name == "MQTT"), None)
            if mqtt:
                mqtt.connect()

    def connect(self):
        for c in self._connectors:
            c.connect()

    def disconnect(self):
        for c in self._connectors:
            c.disconnect()

    ## @brief Dispatch a tag/value pair to the connector(s) that declared interest in that tag.
    ## If a connector's send_tags is None it accepts all tags (backwards-compatible default).
    def send(self, tag: str, value: float):
        for c in self._connectors:
            if c._send_tags is None or tag in c._send_tags:
                c.send(tag, value)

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
