# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT pipeline — composes MqttController with the shared Pipeline base. Qt-free.

from ppc.connectors.atomic.mqtt import MqttController
from ppc.connectors.atomic.pipeline import Pipeline


## @brief Wires MqttController into the shared receive/send unit. Outgoing tag/value pairs
## are serialized and published to the pipeline's own topic. No Qt dependency.
## @ingroup connectors
class MqttPipeline(Pipeline):

    ## @param topic Publish topic for outgoing messages.
    def __init__(self, topic: str = "diyPressoOne/settings"):
        super().__init__(MqttController(), "mqtt_pipeline")
        self._topic = topic

    ## @brief Serialize a tag/value pair via InfluxBuilder and publish it to the pipeline's topic.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", self._topic, payload)
        self._transport.send(self._topic, payload)
