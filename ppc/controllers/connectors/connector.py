# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all Qt-facing connectors.

from PySide6.QtCore import QObject, Signal


## @brief Interface contract for all connectors.
## Each connector must implement connect(), disconnect() and open_config_dialog().
## dataReady and statusChanged are inherited and must not be redefined.
class Connector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming message.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    def __init__(self, parent=None):
        super().__init__(parent)
        for m in ('connect', 'disconnect', 'open_config_dialog'):
            if getattr(type(self), m) is getattr(Connector, m):
                raise TypeError(f"{type(self).__name__} must implement '{m}'")

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def open_config_dialog(self, parent=None) -> bool: ...
