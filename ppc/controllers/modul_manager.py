# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Central module manager. Owns and wires all connectors, filters and writers.

from PySide6.QtCore import QObject, Signal, QSettings

from ppc.controllers.connectors.mqtt_connector import MqttConnector
from ppc.controllers.connectors.serial_connector import SerialConnector
from ppc.controllers.filters.Qt_data_filter import QtDataFilter
from ppc.fileIO.influx_csv_writer import InfluxCsvWriter


## @brief Central wiring point. Owns and connects all active connectors, filters and writers.
## MainWindow only interacts with this class — it has no direct knowledge of the pipeline internals.
class ModuleManager(QObject):

    connectionStatus = Signal(str, bool)  ##< Forwarded from the active connector: (name, connected)
    filterOutput     = Signal(str, float, float)  ##< Forwarded from QtDataFilter: (field, timestamp, value)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._connectors = [MqttConnector("espresso/settings"), SerialConnector()]
        self._filter = QtDataFilter("temperature", 0.0, 130.0)
        self.csv_writer = InfluxCsvWriter()
        self._wire()
        self._load_settings()

    def _wire(self):
        for c in self._connectors:
            c.dataReady.connect(self._filter.process)
            c.dataReady.connect(self.csv_writer.write_to_csv)
            c.statusChanged.connect(self.connectionStatus)

        self._filter.filterOutput.connect(self.filterOutput)

    def _load_settings(self):
        s = QSettings("PlotProcessControl", "DiyPresso")
        s.beginGroup("mqtt")
        broker     = s.value("broker",    "127.0.0.1")
        port       = int(s.value("port", 1883))
        topic      = s.value("topic",    "espresso")
        keep_alive = int(s.value("keep_alive", 60))
        s.endGroup()
        self._connectors[0].set_settings(broker=broker, port=port, topic=topic, keep_alive_time=keep_alive)

        s.beginGroup("serial")
        serial_port     = s.value("port",     "/dev/ttyACM0")
        serial_baudrate = int(s.value("baudrate", 115200))
        s.endGroup()
        self._connectors[1].set_settings(port=serial_port, baudrate=serial_baudrate)

        if s.contains("mqtt/broker"):
            self.connect()

    def connect(self):
        self._connectors[0].connect_broker()

    def disconnect(self):
        self._connectors[0].disconnect_broker()
        self._connectors[1].disconnect_port()

    def send(self, tag: str, value: float):
        self._connectors[0].send(tag, value)

    ## @brief Open the configuration dialog for all active connectors.
    ## Each connector manages its own dialog and persistence.
    def open_connector_config(self, parent=None):
        for connector in self._connectors:
            connector.open_config_dialog(parent)

    ## @brief Teardown hook — called before a connector is unloaded. Implement when T012b is active.
    def unload(self):
        pass
