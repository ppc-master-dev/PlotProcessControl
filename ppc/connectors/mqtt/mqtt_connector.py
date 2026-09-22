# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt-facing MQTT connector: wires MqttPipeline into a Qt unit.

from PySide6.QtCore import Signal, Qt, QSettings
from ppc.platform.app_identity import app_settings
from ppc.connectors.abc.connector import Connector
from ppc.connectors.atomic.mqtt_pipeline import MqttPipeline
from ppc.connectors.mqtt.mqtt_config_dialog import MqttConfigDialog
from ppc.contracts import ContractDict, SetPoint
import logging


## @brief Qt-facing connector unit: composes MqttPipeline.
## Parsed incoming dicts are emitted via dataReady; outgoing tag/value pairs are forwarded
## to the pipeline for serialization and publish.
## @ingroup connectors
class MqttConnector(Connector):

    output_type = ContractDict  ##< Produces parsed LP dicts via dataReady.
    input_type  = SetPoint      ##< Accepts (tag, value) setpoints via send().
    capability  = "inout"

    _raw_data   = Signal(dict)       # thread handoff: paho-thread → main thread
    _raw_status = Signal(str, bool)  # thread handoff: paho-thread → main thread

    ## @param topic         Subscribe filter (may contain wildcards). Required, not defaulted —
    ## the real default lives in config.py's CONNECTOR_CONFIG; a second copy here only invited
    ## drift (T106).
    ## @param publish_topic Concrete publish target for outgoing messages — see MqttController's
    ## own note on why this is separate from "topic" (T122).
    ## @param measurement   Forwarded to MqttPipeline/InfluxBuilder — see InfluxBuilder's own note.
    ## @param send_tags     Tags this connector accepts via send(); None means accept all.
    ## @param parent        Qt parent object.
    def __init__(self, topic: str, publish_topic: str, measurement: str,
                 send_tags: list | None = None, parent=None):
        super().__init__(parent, name="MQTT")
        self._send_tags = send_tags
        self._pipeline = MqttPipeline(topic, publish_topic, measurement)
        self._log      = logging.getLogger('ppc.connector.mqtt')
        self._raw_data.connect(self.dataReady, Qt.ConnectionType.QueuedConnection)
        self._raw_status.connect(self.statusChanged, Qt.ConnectionType.QueuedConnection)
        self._pipeline.set_output_callback(self._raw_data.emit)
        self._pipeline.set_status_callback(self._raw_status.emit)

    ## @brief Start the MQTT connection via the pipeline.
    def open(self) -> None:
        self._pipeline.start_connection()

    ## @brief Stop the MQTT connection via the pipeline.
    def close(self) -> None:
        self._pipeline.stop_connection()

    ## @brief Forward a tag/value pair to the pipeline for serialization and publish.
    def send(self, tag: str, value: float):
        self._pipeline.send(tag, value)

    ## @brief Return current MQTT settings as a dict.
    def get_settings(self) -> dict:
        return self._pipeline.get_settings()

    ## @brief Apply new MQTT settings.
    def set_settings(self, **kwargs):
        self._pipeline.set_settings(**kwargs)

    ## @brief Open the MQTT configuration dialog; apply and persist settings on accept.
    def open_config_dialog(self, parent=None) -> bool:
        settings = self.get_settings()
        dialog = MqttConfigDialog(
            broker=settings["broker"],
            port=settings["port"],
            topic=settings["topic"],
            publish_topic=settings["publish_topic"],
            keep_alive=settings["keep_alive_time"],
            parent=parent
        )
        if dialog.exec():
            new_settings = dialog.get_settings()
            self.set_settings(**new_settings)
            self.save_settings(app_settings())
            return True
        return False

    ## @brief Read broker/port/topic/publish_topic/keep_alive from this connector's QSettings
    ## group and apply them.
    ## @note Falls back to the value already set (from the constructor, i.e. config.py's
    ## CONNECTOR_CONFIG) when a key isn't persisted yet — not a second hardcoded literal,
    ## which had drifted out of sync with config.py's topic default (T106).
    def load_settings(self, s: QSettings) -> None:
        current = self.get_settings()
        s.beginGroup(self.settings_group)
        self.set_settings(
            broker=s.value("broker", current["broker"]),
            port=self._settings_int(s, "port", current["port"]),
            topic=s.value("topic", current["topic"]),
            publish_topic=s.value("publish_topic", current["publish_topic"]),
            keep_alive_time=self._settings_int(s, "keep_alive", current["keep_alive_time"]),
        )
        s.endGroup()

    ## @brief Write current broker/port/topic/publish_topic/keep_alive to this connector's
    ## QSettings group.
    def save_settings(self, s: QSettings) -> None:
        settings = self.get_settings()
        s.beginGroup(self.settings_group)
        s.setValue("broker",        settings["broker"])
        s.setValue("port",          settings["port"])
        s.setValue("topic",         settings["topic"])
        s.setValue("publish_topic", settings["publish_topic"])
        s.setValue("keep_alive",    settings["keep_alive_time"])
        s.endGroup()

    ## @brief Auto-connect on startup if a broker was already persisted.
    def should_auto_connect(self, s: QSettings) -> bool:
        return s.contains(f"{self.settings_group}/broker")
