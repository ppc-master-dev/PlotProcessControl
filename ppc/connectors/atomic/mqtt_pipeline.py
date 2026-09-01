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

    ## @param topic Initial publish/subscribe topic, seeded into the transport (single source
    ## of truth — see send()'s @note). Required, not defaulted — the real default lives in
    ## config.py's CONNECTOR_CONFIG; a second copy here only invited drift (see T106).
    def __init__(self, topic: str):
        super().__init__(MqttController(), "mqtt_pipeline")
        self._transport.set_settings(topic=topic)

    ## @brief Serialize a tag/value pair via InfluxBuilder and publish it to the transport's
    ## current topic.
    ## @note Reads the topic fresh from the transport on every call instead of caching it —
    ## the same "topic" setting also drives MqttController's subscribe side, and set_settings()
    ## only updates the transport. A cached copy here would silently drift from the actual
    ## subscribe topic on any settings change (dialog or persisted), same bug class as T106.
    def send(self, tag: str, value: float):
        topic = self._transport.get_settings()["topic"]
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", topic, payload)
        self._transport.send(topic, payload)
