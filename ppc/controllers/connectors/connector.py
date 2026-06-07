# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all Qt-facing connectors.

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel


## @brief Interface contract for all connectors.
## Each connector must implement connect(), disconnect() and open_config_dialog().
## get_menu() and get_status_widget() are optional hooks for dynamic UI contribution.
class Connector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming message.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    def __init__(self, parent=None, *, name: str = "?"):
        super().__init__(parent)
        for m in ('connect', 'disconnect', 'open_config_dialog'):
            if getattr(type(self), m) is getattr(Connector, m):
                raise TypeError(f"{type(self).__name__} must implement '{m}'")
        self._status_label = QLabel(f"{name} ○")
        self._status_label.setStyleSheet("color: red;")
        self.statusChanged.connect(self._update_status)

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def open_config_dialog(self, parent=None) -> bool: ...

    ## @brief Send a tag/value pair. No-op by default; override to add send capability.
    def send(self, tag: str, value: float) -> None: ...

    ## @brief Return this connector's QMenu contribution, or None.
    def get_menu(self):
        return None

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
