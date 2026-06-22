# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT pipeline — composes MqttController and InfluxParser. Qt-free.

import logging
from ppc.controllers.connections.mqtt import MqttController
from ppc.controllers.parsers.influx_parser import InfluxParser


## @brief Wires MqttController and InfluxParser into a single receive/send unit.
## Output callback delivers parsed dicts; no Qt dependency.
## @ingroup connectors
class MqttPipeline:

    def __init__(self):
        self._ctrl   = MqttController()
        self._parser = InfluxParser()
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

    ## @brief Publish a raw payload string to the given topic.
    def send(self, topic: str, payload: str):
        self._ctrl.send(topic, payload)

    def _on_raw(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            if self._output_callback:
                self._output_callback(result)
        else:
            self._log.error("Parse failed: %s", payload)
