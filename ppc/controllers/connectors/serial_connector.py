# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing Serial connector: wires SerialController and InfluxParser into one unit.

from PySide6.QtCore import QObject, Signal
from ppc.controllers.connections.serial import SerialController
from ppc.controllers.parsers.influx_parser import InfluxParser
import logging


## @brief Qt-facing connector unit: composes SerialController and InfluxParser.
## Receives raw serial payloads, parses them, and emits typed dicts via dataReady.
class SerialConnector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming line.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    ## @param parent Qt parent object.
    def __init__(self, parent=None):
        super().__init__(parent)
        self._serial = SerialController()
        self._parser = InfluxParser()
        self._log    = logging.getLogger('ppc.connector.serial')
        self._serial.set_output_callback(self._on_message)
        self._serial.set_status_callback(self._on_status_changed)

    def _on_message(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            self.dataReady.emit(result)
        else:
            self._log.error("Empty parse result for payload: %s", payload)

    def _on_status_changed(self, name: str, connected: bool):
        self.statusChanged.emit(name, connected)

    ## @brief Open the serial port.
    def connect_port(self):
        self._serial.start_connection()

    ## @brief Close the serial port.
    def disconnect_port(self):
        self._serial.stop_connection()

    ## @brief Return current serial settings as a dict.
    def get_settings(self) -> dict:
        return self._serial.get_settings()

    ## @brief Apply new serial settings.
    def set_settings(self, **kwargs):
        self._serial.set_settings(**kwargs)

    ## @brief Open the serial configuration dialog; apply and persist settings on accept.
    ## @param parent Qt parent widget.
    ## @return True if the user accepted the dialog.
    def open_config_dialog(self, parent=None) -> bool:
        from ppc.ui.dialogs.serial_config_dialog import SerialConfigDialog
        from PySide6.QtCore import QSettings
        settings = self.get_settings()
        dialog = SerialConfigDialog(
            port=settings["port"],
            baudrate=settings["baudrate"],
            parent=parent
        )
        if dialog.exec():
            self.set_settings(**dialog.get_settings())
            s = QSettings("PlotProcessControl", "DiyPresso")
            s.beginGroup("serial")
            s.setValue("port",     self._serial.get_settings()["port"])
            s.setValue("baudrate", self._serial.get_settings()["baudrate"])
            s.endGroup()
            return True
        return False
