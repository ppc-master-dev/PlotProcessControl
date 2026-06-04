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

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        required = {'connect', 'disconnect', 'open_config_dialog'}
        missing = required - set(cls.__dict__)
        if missing:
            raise TypeError(f"{cls.__name__} must implement: {missing}")

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def open_config_dialog(self, parent=None) -> bool: ...
