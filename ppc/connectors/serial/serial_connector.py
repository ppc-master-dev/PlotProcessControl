# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing Serial connector: wires SerialPipeline into a Qt unit.

from PySide6.QtCore import Signal, Qt, QSettings
from ppc.platform.app_identity import app_settings
from ppc.connectors.abc.connector import Connector
from ppc.connectors.atomic.serial_pipeline import SerialPipeline
from ppc.connectors.serial.serial_config_dialog import SerialConfigDialog
from ppc.contracts import ContractDict, SetPoint
import logging


## @brief Qt-facing Serial connector: wires SerialPipeline into a Qt unit.
## Receives parsed dicts from the pipeline and emits them via dataReady.
## Outgoing values are forwarded to the pipeline for serialization.
## @ingroup connectors
class SerialConnector(Connector):

    output_type = ContractDict  ##< Produces parsed LP dicts via dataReady.
    input_type  = SetPoint      ##< Accepts (tag, value) setpoints via send().

    _raw_data   = Signal(dict)       # thread handoff: serial-thread → main thread
    _raw_status = Signal(str, bool)  # thread handoff: serial-thread → main thread

    ## @param measurement Forwarded to SerialPipeline/InfluxBuilder — see InfluxBuilder's own note.
    ## @param send_tags   Tags this connector accepts via send(); None means accept all.
    ## @param parent      Qt parent object.
    def __init__(self, measurement: str, send_tags: list | None = None, parent=None):
        super().__init__(parent, name="Serial")
        self._send_tags = send_tags
        self._pipeline = SerialPipeline(measurement)
        self._log      = logging.getLogger('ppc.connector.serial')
        self._raw_data.connect(self.dataReady, Qt.ConnectionType.QueuedConnection)
        self._raw_status.connect(self.statusChanged, Qt.ConnectionType.QueuedConnection)
        self._pipeline.set_output_callback(self._raw_data.emit)
        self._pipeline.set_status_callback(self._raw_status.emit)




    ## @brief Forward a tag/value pair to the pipeline for serialization and write.
    def send(self, tag: str, value: float):
        self._pipeline.send(tag, value)

    ## @brief Open the serial port.
    def open(self) -> None:
        self._pipeline.start_connection()

    ## @brief Close the serial port.
    def close(self) -> None:
        self._pipeline.stop_connection()




    ## @brief Return current serial settings as a dict.
    def get_settings(self) -> dict:
        return self._pipeline.get_settings()

    ## @brief Apply new serial settings.
    def set_settings(self, **kwargs):
        self._pipeline.set_settings(**kwargs)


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
            self.save_settings(app_settings())
            return True
        return False




    ## @brief Read port/baudrate from this connector's QSettings group and apply them.
    ## @note Falls back to the value already set (from the constructor) when a key isn't
    ## persisted yet — not a second hardcoded literal that could drift from config.py.
    def load_settings(self, s: QSettings) -> None:
        current = self.get_settings()
        s.beginGroup(self.settings_group)
        self.set_settings(
            port=s.value("port", current["port"]),
            baudrate=self._settings_int(s, "baudrate", current["baudrate"]),
        )
        s.endGroup()


    ## @brief Write current port/baudrate to this connector's QSettings group.
    def save_settings(self, s: QSettings) -> None:
        settings = self.get_settings()
        s.beginGroup(self.settings_group)
        s.setValue("port",     settings["port"])
        s.setValue("baudrate", settings["baudrate"])
        s.endGroup()
