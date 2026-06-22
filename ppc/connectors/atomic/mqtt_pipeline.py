# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT pipeline — composes MqttController, InfluxParser and InfluxBuilder. Qt-free.

import logging
from ppc.connectors.atomic.mqtt import MqttController
from ppc.connectors.atomic.influx_parser import InfluxParser
from ppc.connectors.atomic.influx_builder import InfluxBuilder


## @brief Wires MqttController, InfluxParser and InfluxBuilder into a single receive/send unit.
## Output callback delivers parsed dicts; outgoing tag/value pairs are serialized and published
## to the pipeline's own topic. No Qt dependency.
## @ingroup connectors
class MqttPipeline:

    ## @param topic Publish topic for outgoing messages.
    def __init__(self, topic: str = "diyPressoOne/settings"):
        self._ctrl    = MqttController()
        self._parser  = InfluxParser()
        self._builder = InfluxBuilder()
        self._topic   = topic
        self._output_callback = None
        self._log = logging.getLogger('ppc.mqtt_pipeline')
        self._ctrl.set_output_callback(self._on_raw)

    ## @brief Register a callback invoked on every successfully parsed message: cb(data: dict).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._ctrl.set_status_callback(cb)

    def set_settings(self, **kwargs):
        self._ctrl.set_settings(**kwargs)

    def get_settings(self) -> dict:
        return self._ctrl.get_settings()

    def start_connection(self):
        self._ctrl.start_connection()

    def stop_connection(self):
        self._ctrl.stop_connection()

    ## @brief Serialize a tag/value pair via InfluxBuilder and publish it to the pipeline's topic.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", self._topic, payload)
        self._ctrl.send(self._topic, payload)

    ## @brief Parse one raw payload; forward the result via the output callback on success,
    ## log and drop it on parse failure.
    def _on_raw(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            if self._output_callback:
                self._output_callback(result)
        else:
            self._log.error("Parse failed: %s", payload)
