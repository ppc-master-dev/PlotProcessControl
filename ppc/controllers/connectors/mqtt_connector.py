# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing MQTT connector: wires MqttPipeline and InfluxBuilder into one unit.

from PySide6.QtCore import Signal, Slot, Qt
from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction
from ppc.controllers.connectors.connector import Connector
from ppc.controllers.connections.mqtt_pipeline import MqttPipeline
from ppc.controllers.serializers.influx_builder import InfluxBuilder
import logging


## @brief Qt-facing connector unit: composes MqttPipeline and InfluxBuilder.
## Parsed incoming dicts are emitted via dataReady; outgoing values are serialized and published.
class MqttConnector(Connector):

    _raw_data   = Signal(dict)       # thread handoff: paho-thread → main thread
    _raw_status = Signal(str, bool)  # thread handoff: paho-thread → main thread

    ## @param topic  Publish topic for outgoing messages.
    ## @param parent Qt parent object.
    def __init__(self, topic: str, parent=None):
        super().__init__(parent, name="MQTT")
        self._pipeline = MqttPipeline()
        self._builder  = InfluxBuilder()
        self._topic    = topic
        self._log      = logging.getLogger('ppc.connector.mqtt')
        self._raw_data.connect(self.dataReady, Qt.ConnectionType.QueuedConnection)
        self._raw_status.connect(self.statusChanged, Qt.ConnectionType.QueuedConnection)
        self._pipeline.set_output_callback(self._raw_data.emit)
        self._pipeline.set_status_callback(self._raw_status.emit)

    def connect(self) -> None:
        self._pipeline.start_connection()

    def disconnect(self) -> None:
        self._pipeline.stop_connection()

    ## @brief Serialize tag/value and publish to the connector's topic.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", self._topic, payload)
        self._pipeline.send(self._topic, payload)

    ## @brief Return current MQTT settings as a dict.
    def get_settings(self) -> dict:
        return self._pipeline.get_settings()

    ## @brief Apply new MQTT settings.
    def set_settings(self, **kwargs):
        self._pipeline.set_settings(**kwargs)

    def get_menu(self) -> QMenu:
        menu = QMenu("MQTT")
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

    ## @brief Open the MQTT configuration dialog; apply and persist settings on accept.
    def open_config_dialog(self, parent=None) -> bool:
        from ppc.ui.dialogs.mqtt_config_dialog import MqttConfigDialog
        from PySide6.QtCore import QSettings
        settings = self.get_settings()
        dialog = MqttConfigDialog(
            broker=settings["broker"],
            port=settings["port"],
            topic=settings["topic"],
            keep_alive=settings["keep_alive_time"],
            parent=parent
        )
        if dialog.exec():
            new_settings = dialog.get_settings()
            self.set_settings(**new_settings)
            s = QSettings("PlotProcessControl", "DiyPresso")
            s.beginGroup("mqtt")
            s.setValue("broker",     new_settings["broker"])
            s.setValue("port",       new_settings["port"])
            s.setValue("topic",      new_settings["topic"])
            s.setValue("keep_alive", new_settings["keep_alive_time"])
            s.endGroup()
            return True
        return False
