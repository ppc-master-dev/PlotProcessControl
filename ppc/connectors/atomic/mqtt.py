# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT client Atomic — composes paho, Qt-free, delivers payloads via registerable callback.

import paho.mqtt.client as mqtt
import logging


## @brief Manages the paho MQTT connection lifecycle, subscriptions and publish.
## Incoming messages are delivered via a registered output callback; no Qt dependency.
## @note paho invokes _on_connect/_on_disconnect/_on_message on its own network thread, not the
## caller's thread. Registered callbacks must hand off to the main/Qt thread themselves
## (see MqttConnector's QueuedConnection signals).
## @ingroup connectors
class MqttController:

    ## @brief Construct the paho client and its callback wiring; connection settings start at
    ## localhost:1883 with no topic until set_settings() configures one.
    ## @note "topic" is the subscribe filter (may contain wildcards); "publish_topic" is the
    ## concrete outgoing target — kept as two separate settings, not one. A shared single topic
    ## broke in two ways once send() first ran against real hardware (T122): a wildcard
    ## subscribe filter is not a valid publish target (paho raises ValueError), and this
    ## project's device firmware (PpcMqtt, T034/T046) subscribes on the plain prefix but
    ## publishes on prefix+MAC-suffix for multi-device collision avoidance — so the topic a
    ## device listens on and the topic it publishes telemetry on were never the same string
    ## to begin with.
    def __init__(self):
        # paho's type stub doesn't export CallbackAPIVersion, despite it being real, current
        # public paho-mqtt 2.x API — known stub gap, not a real issue.
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)  # pyright: ignore[reportPrivateImportUsage]
        self._client.on_connect    = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message    = self._on_message
        self._broker          = "127.0.0.1"
        self._port            = 1883
        self._topic           = None   ##< Subscribe filter — may contain MQTT wildcards.
        self._publish_topic   = None   ##< Concrete publish target — must not contain wildcards.
        self._keep_alive_time = 60
        self._sub_qos         = 2  ##< Requested only — effective QoS is min(pub_qos, sub_qos) per MQTT spec.
        self._pub_qos         = 1  ##< Requested only — effective QoS is min(pub_qos, sub_qos) per MQTT spec.
        self._output_callback = None
        self._status_callback = None
        self._log = logging.getLogger('ppc.mqtt')

    ## @brief Register a callback invoked on every incoming payload: cb(payload: str).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._status_callback = cb

    ## @brief Start the MQTT connection.
    def start_connection(self):
        if self._topic:
            try:
                self._client.connect(self._broker, self._port, self._keep_alive_time)
                self._client.loop_start()
            except OSError as e:
                self._log.error("Connection failed: %s", e)
                if self._status_callback:
                    self._status_callback("MQTT", False)
        else:
            self._log.warning("No Connection Profile!")

    ## @brief Stop the connection.
    def stop_connection(self):
        self._client.loop_stop()
        self._log.info("Connection terminated")
        self._client.disconnect()

    ## @brief Update connection settings. Omitted parameters are left unchanged.
    def set_settings(self, broker=None, port=None, topic=None, publish_topic=None,
                      keep_alive_time=None, sub_qos=None, pub_qos=None):
        if broker          is not None: self._broker          = broker
        if port            is not None: self._port            = port
        if topic           is not None: self._topic           = topic
        if publish_topic   is not None: self._publish_topic   = publish_topic
        if keep_alive_time is not None: self._keep_alive_time = keep_alive_time
        if sub_qos         is not None: self._sub_qos         = sub_qos
        if pub_qos         is not None: self._pub_qos         = pub_qos

    ## @brief Return current settings as a dict.
    ## @note sub_qos/pub_qos are the requested levels, not a guarantee — the broker negotiates
    ## down to min(pub_qos, sub_qos) for actual delivery.
    def get_settings(self) -> dict:
        return {
            "broker":          self._broker,
            "port":            self._port,
            "topic":           self._topic,
            "publish_topic":   self._publish_topic,
            "keep_alive_time": self._keep_alive_time,
            "sub_qos":         self._sub_qos,
            "pub_qos":         self._pub_qos,
        }

    ## @brief Publish a payload string to the given topic.
    def send(self, topic: str, payload: str):
        self._client.publish(topic, payload, self._pub_qos)

    ## @brief paho connect callback. Subscribes here, not in start_connection() — paho only
    ## allows subscribe() after the broker has acknowledged the connection.
    def _on_connect(self, client, userdata, connect_flags, reason_code, properties):
        if reason_code.is_failure:
            self._log.warning("Connection failed. Code: %s", reason_code)
            if self._status_callback:
                self._status_callback("MQTT", False)
        else:
            self._log.info("Connected with %s", self._broker)
            assert self._topic is not None  # guaranteed by start_connection()'s gate
            self._client.subscribe(self._topic, self._sub_qos)
            self._log.info("Subscribed to: %s", self._topic)
            if self._status_callback:
                self._status_callback("MQTT", True)

    ## @brief paho callback (network thread): log the disconnect and report the status as down.
    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self._log.info("Disconnected from %s", self._broker)
        if self._status_callback:
            self._status_callback("MQTT", False)

    ## @brief paho callback (network thread): hand the decoded payload to the output callback.
    def _on_message(self, client, userdata, msg):
        payload = msg.payload.decode()
        if self._output_callback:
            self._output_callback(payload)
