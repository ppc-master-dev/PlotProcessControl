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

    ## Narrows the base's untyped transport to the concrete controller, so pyright checks the
    ## protocol-specific send() call and pyreverse draws the Pipeline → Controller link.
    _transport: MqttController

    ## @param topic         Initial subscribe filter, seeded into the transport. May contain
    ## MQTT wildcards. Required, not defaulted — the real default lives in config.py's
    ## CONNECTOR_CONFIG; a second copy here had already drifted out of sync once.
    ## @param publish_topic Initial publish target, seeded into the transport (single source
    ## of truth — see send()'s @note). Must be a concrete topic, no wildcards — see
    ## MqttController's own note on why this is a separate setting from "topic".
    ## @param measurement Forwarded to the shared Pipeline base — see InfluxBuilder's own note.
    def __init__(self, topic: str, publish_topic: str, measurement: str):
        super().__init__(MqttController(), "mqtt_pipeline", measurement)
        self._transport.set_settings(topic=topic, publish_topic=publish_topic)


    ## @brief Serialize a tag/value pair via InfluxBuilder and publish it to the transport's
    ## current publish topic.
    ## @note Reads the topic fresh from the transport on every call instead of caching it —
    ## set_settings() only updates the transport, so a cached copy here would silently drift
    ## from the actual publish topic on any settings change (dialog or persisted) — the same
    ## kind of drift as a duplicated default.
    ## @note An empty publish topic means "sending not configured" (the fresh-install default)
    ## and skips the publish — paho would raise on an empty topic.
    def send(self, tag: str, value: float):
        topic = self._transport.get_settings()["publish_topic"]
        if not topic:
            self._log.warning("No publish topic set, dropped: %s=%s", tag, value)
            return
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s -> %s", topic, payload)
        self._transport.send(topic, payload)
