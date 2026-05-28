# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing MQTT connector: wires mqttController, parser and builder into one unit.

from PySide6.QtCore import QObject, Signal
from ppc.controllers.connections.mqtt import MqttController
from ppc.controllers.parsers.influx_parser import InfluxParser
from ppc.controllers.serializers.influx_builder import InfluxBuilder
import logging

## @brief Qt-facing connector unit: composes MqttController, InfluxParser and InfluxBuilder.
## Receives raw MQTT payloads, parses them, and emits typed dicts via dataReady.
## Outgoing values are serialized to InfluxDB Line Protocol and published via send().
class MqttConnector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming message.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    ## @param topic  Publish topic for outgoing messages.
    ## @param parent Qt parent object.
    def __init__(self, topic: str, parent=None):
        super().__init__(parent)
        self._mqtt = MqttController()
        self._parser = InfluxParser()
        self._builder = InfluxBuilder()
        self._topic = topic
        self._log = logging.getLogger('ppc.connector.mqtt')
        self._mqtt.set_status_callback(self._on_status_changed)
        self._wire()

    def _wire(self):
        self._mqtt.set_output_callback(self._on_message)

    def _on_message(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            self.dataReady.emit(result)
        else:
            self._log.error("Empty parse result for payload: %s", payload)

    def _on_status_changed(self, name: str, connected: bool):
        self.statusChanged.emit(name, connected)

    ## @brief Start the MQTT connection.
    def connect_broker(self):
        self._mqtt.start_connection()

    ## @brief Stop the MQTT connection.
    def disconnect_broker(self):
        self._mqtt.stop_connection()

    ## @brief Serialize tag/value and publish to the connector's topic.
    ## @param tag   Field name.
    ## @param value Numeric value.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", self._topic, payload)
        self._mqtt.send(self._topic, payload)

    ## @brief Return current MQTT settings as a dict.
    def get_settings(self) -> dict:
        return self._mqtt.get_settings()

    ## @brief Apply new MQTT settings. Accepts the same kwargs as MqttController.set_settings().
    def set_settings(self, **kwargs):
        self._mqtt.set_settings(**kwargs)

    ## @brief Open the MQTT configuration dialog; apply and persist settings on accept.
    ## @param parent Qt parent widget.
    ## @return True if the user accepted the dialog.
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
