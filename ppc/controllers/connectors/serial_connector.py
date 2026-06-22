# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing Serial connector: wires SerialController and InfluxParser into one unit.

from PySide6.QtCore import Signal, Qt, QSettings
from ppc.core.settings import QSETTINGS_ORG, QSETTINGS_APP
from ppc.controllers.connectors.connector import Connector
from ppc.controllers.connections.serial import SerialController
from ppc.controllers.parsers.influx_parser import InfluxParser
from ppc.controllers.serializers.influx_builder import InfluxBuilder
from ppc.ui.dialogs.serial_config_dialog import SerialConfigDialog
import logging


## @brief Qt-facing connector unit: composes SerialController, InfluxParser and InfluxBuilder.
## Receives raw serial payloads, parses them, and emits typed dicts via dataReady.
## Outgoing values are serialized and written to the port.
## @ingroup connectors
class SerialConnector(Connector):

    _raw_data   = Signal(dict)       # thread handoff: serial-thread → main thread
    _raw_status = Signal(str, bool)  # thread handoff: serial-thread → main thread

    ## @param parent Qt parent object.
    def __init__(self, parent=None):
        super().__init__(parent, name="Serial")
        self._serial  = SerialController()
        self._parser  = InfluxParser()
        self._builder = InfluxBuilder()
        self._log     = logging.getLogger('ppc.connector.serial')
        self._raw_data.connect(self.dataReady, Qt.ConnectionType.QueuedConnection)
        self._raw_status.connect(self.statusChanged, Qt.ConnectionType.QueuedConnection)
        self._serial.set_output_callback(self._on_message)
        self._serial.set_status_callback(self._raw_status.emit)

    def _on_message(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            self._raw_data.emit(result)
        else:
            self._log.error("Parse failed for payload: %s", payload)

    ## @brief Serialize tag/value and write it to the serial port.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s", payload)
        self._serial.send(payload)

    ## @brief Open the serial port.
    def connect(self) -> None:
        self._serial.start_connection()

    ## @brief Close the serial port.
    def disconnect(self) -> None:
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
        settings = self.get_settings()
        dialog = SerialConfigDialog(
            port=settings["port"],
            baudrate=settings["baudrate"],
            parent=parent
        )
        if dialog.exec():
            new_settings = dialog.get_settings()
            self.set_settings(**new_settings)
            s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
            s.beginGroup("serial")
            s.setValue("port",     new_settings["port"])
            s.setValue("baudrate", new_settings["baudrate"])
            s.endGroup()
            return True
        return False
