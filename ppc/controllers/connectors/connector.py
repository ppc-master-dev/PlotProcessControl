# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all Qt-facing connectors.

## @defgroup connectors Connectors
## @brief How Connectors are built: a Connector (ABC) composes one or more Qt-free Atomics
## and exposes them through one interface.
##
## Each concrete Connector (MqttConnector, SerialConnector) wraps a transport Atomic
## (MqttController, SerialController) and shares InfluxParser/InfluxBuilder for wire-format
## parsing and serialization. The Connector ABC enforces connect()/disconnect()/
## open_config_dialog() at subclass-definition time via __init_subclass__ (not abc.ABCMeta —
## see Processor for why). Active Connectors are discovered via Entry Points
## ("ppc.connectors") and owned by ConnectorManager (see @ref managers).

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel, QMenu
from PySide6.QtGui import QAction


## @brief Interface contract for all connectors.
## Each connector must implement connect(), disconnect() and open_config_dialog().
## get_menu() and get_status_widget() are optional hooks for dynamic UI contribution.
## @ingroup connectors
class Connector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming message.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    def __init__(self, parent=None, *, name: str = "?"):
        super().__init__(parent)
        for m in ('connect', 'disconnect', 'open_config_dialog'):
            if getattr(type(self), m) is getattr(Connector, m):
                raise TypeError(f"{type(self).__name__} must implement '{m}'")
        self._name = name
        self._status_label = QLabel(f"{name} ○")
        self._status_label.setStyleSheet("color: red;")
        self.statusChanged.connect(self._update_status)

    ## @brief Open the connection. Must be overridden; the base implementation is an unreachable stub.
    def connect(self) -> None: ...

    ## @brief Close the connection. Must be overridden; the base implementation is an unreachable stub.
    def disconnect(self) -> None: ...

    ## @brief Open the connector's configuration dialog.
    ## @return True if the user accepted the dialog. Must be overridden; the base implementation
    ## is an unreachable stub.
    def open_config_dialog(self, parent=None) -> bool: ...

    ## @brief Send a tag/value pair. No-op by default; override to add send capability.
    def send(self, tag: str, value: float) -> None: ...

    ## @brief Return a QMenu with Connect, Disconnect and Configure actions.
    def get_menu(self) -> QMenu:
        menu = QMenu(self._name)
        act_connect    = QAction("Connect",      menu)
        act_disconnect = QAction("Disconnect",   menu)
        act_configure  = QAction("Configure...", menu)
        act_connect.triggered.connect(self.connect)
        act_disconnect.triggered.connect(self.disconnect)
        act_configure.triggered.connect(lambda: self.open_config_dialog())
        menu.addAction(act_connect)
        menu.addAction(act_disconnect)
        menu.addSeparator()
        menu.addAction(act_configure)
        return menu

    ## @brief Return the QLabel that reflects connection status.
    def get_status_widget(self) -> QLabel:
        return self._status_label

    def _update_status(self, name: str, connected: bool):
        if connected:
            self._status_label.setText(f"{name} ●")
            self._status_label.setStyleSheet("color: green;")
        else:
            self._status_label.setText(f"{name} ○")
            self._status_label.setStyleSheet("color: red;")
