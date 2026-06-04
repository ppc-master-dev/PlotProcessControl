# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT client wrapping paho-mqtt. Qt-free atomic — delivers payloads via a registerable callback.

import paho.mqtt.client as mqtt
import time, logging

## @brief paho-mqtt client subclass. Manages connection lifecycle, subscriptions and publish.
## Incoming messages are delivered via a registered output callback; no Qt dependency.
class MqttController(mqtt.Client):
    def __init__(self):
        super().__init__(mqtt.CallbackAPIVersion.VERSION2)
        self._broker = "127.0.0.1"
        self._port = 1883
        self._test_topic = "Echotest"
        self._topic = "diyPressoOne"
        self._message = ""
        self._keep_alive_time = 60
        self._sub_qos = 2
        self._pub_qos = 1
        self._output_callback = None
        self._status_callback = None
        self._log = logging.getLogger('ppc.mqtt')

    ## @brief Register a callback invoked on every incoming payload: cb(payload: str).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._status_callback = cb

    ## @brief Starts the MQTT connection using the configured broker address, port, and keep-alive time.
    def start_connection(self):
        if self._topic != "Empty":
            try:
                self.connect(self._broker, self._port, self._keep_alive_time)
                self.loop_start()
            except OSError as e:
                self._log.error("Connection failed: %s", e)
                if self._status_callback:
                    self._status_callback("MQTT", False)
        else:
            self._log.warning("No Connection Profile!")

    ## @brief Stop the Connection.
    def stop_connection(self):
        self.loop_stop()
        self._log.info("Connection terminated")
        self.disconnect()

    ## @brief Update connection settings. All parameters are optional; omitted values are left unchanged.
    ## @param broker          Broker hostname or IP address.
    ## @param port            Broker port number.
    ## @param topic           Subscribe topic.
    ## @param keep_alive_time Keep-alive interval in seconds.
    ## @param sub_qos         Subscription QoS level (0, 1, 2).
    ## @param pub_qos         Publication QoS level (0, 1, 2).
    def set_settings(self, broker=None, port=None, topic=None, keep_alive_time=None, sub_qos=None, pub_qos=None):
        if broker is not None:
            self._broker = broker
        if port is not None:
            self._port = port
        if topic is not None:
            self._topic = topic
        if keep_alive_time is not None:
            self._keep_alive_time = keep_alive_time
        if sub_qos is not None:
            self._sub_qos = sub_qos
        if pub_qos is not None:
            self._pub_qos = pub_qos

    ## @brief Return current settings as a dict.
    def get_settings(self) -> dict:
        return {
            "broker":          self._broker,
            "port":            self._port,
            "topic":           self._topic,
            "keep_alive_time": self._keep_alive_time,
        }

    ## @brief Callback invoked on successful MQTT connection.
    ## @param client       The paho client instance.
    ## @param userdata     User-defined data set via user_data_set(); unused here.
    ## @param connect_flags ConnectFlags namedtuple (e.g. session_present).
    ## @param reason_code  ReasonCode object (paho 2.x) — use `.is_failure`, not an int comparison.
    ## @param properties   MQTT 5.0 extension; `None` on MQTT 3.1.1.
    ## @note Do not call directly. Invoked by paho-mqtt.
    def on_connect(self, client, userdata, connect_flags, reason_code, properties):
        if reason_code.is_failure:
            self._log.warning("Connection failed. Code: %s", reason_code)
            if self._status_callback:
                self._status_callback("MQTT", False)
        else:
            self._log.info("Connected with %s", self._broker)
            self.subscribe(self._topic, self._sub_qos)
            self._log.info("Subscribed to: %s", self._topic)
            if self._status_callback:
                self._status_callback("MQTT", True)

    ## @brief Callback invoked on MQTT disconnection.
    ## @param client          The paho client instance.
    ## @param userdata        User-defined data set via user_data_set(); unused here.
    ## @param disconnect_flags DisconnectFlags namedtuple (paho 2.x).
    ## @param reason_code     ReasonCode object; `None` on clean client-initiated disconnect.
    ## @param properties      MQTT 5.0 extension; `None` on MQTT 3.1.1.
    ## @note Do not call directly. Invoked by paho-mqtt.
    def on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self._log.info("Disconnected from %s", self._broker)
        if self._status_callback:
            self._status_callback("MQTT", False)

    ## @brief Callback invoked on MQTT-message receive.
    ## @note Do not call directly. Invoked by paho-mqtt.
    def on_message(self, client, userdata, msg):
        payload = msg.payload.decode()
        if payload == self._message:
            self._log.debug("EchoTest: OK")
        else:
            if self._output_callback:
                self._output_callback(payload)

    ## @brief Publish a payload string to the given topic using pub_qos.
    def send(self, topic: str, payload: str):
        self.publish(topic, payload, self._pub_qos)

    ## @brief Testfunction Echotest.
    def run_echo_test(self):
        message_memory = None
        topic_memory = None
        self._log.debug("Connected to %s ...", self._broker)
        self.start_connection()
        try:
            topic_memory = self._topic
            self._topic = self._test_topic
            message_memory = self._message
            self._message = "Hello Echo!"
            time.sleep(1)
            self._log.debug("Send Message: %s", self._message)
            self.publish(self._topic, self._message, self._pub_qos)
            time.sleep(2)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop_connection()
            if topic_memory is not None: self._topic = topic_memory
            if message_memory is not None: self._message = message_memory
