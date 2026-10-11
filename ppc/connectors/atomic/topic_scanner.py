# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief MQTT topic discovery Atomic — listens on "#" for a while and collects topic names.
## Qt-free; the caller decides how long to listen (see MqttConfigDialog's scan timer).

import threading
import paho.mqtt.client as mqtt
import logging


## @brief Discovers topics on a broker by subscribing to "#" and recording every topic a
## message arrives on between start() and stop().
## @note MQTT has no "list topics" operation — the broker only knows active subscriptions and
## retained messages. A scan therefore only finds retained topics plus whatever is actually
## published while it listens; a device that publishes every 2 s needs a scan longer than that.
## @note Uses its own short-lived paho client, not MqttController's connection — the scan must
## work against the broker/port currently typed into the config dialog, which may differ from
## the live connection's or exist while no connection is open at all.
## @ingroup connectors
class TopicScanner:

    ## @brief Start idle — no client until start() is called.
    def __init__(self):
        self._client: mqtt.Client | None = None
        self._topics: set[str] = set()
        self._lock = threading.Lock()  ##< _on_message runs on paho's network thread.
        self._connected = False
        self._log = logging.getLogger('ppc.mqtt.scan')




    ## @brief Start listening. Non-blocking — connect_async() plus paho's own network thread,
    ## so an unreachable broker never stalls the caller's (UI) thread.
    def start(self, broker: str, port: int):
        self.stop()
        with self._lock:
            self._topics.clear()
        self._connected = False
        # Same stub gap as MqttController: CallbackAPIVersion is real paho 2.x public API.
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)  # pyright: ignore[reportPrivateImportUsage]
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.connect_async(broker, port)
        self._client.loop_start()
        self._log.info("Topic scan started on %s:%s", broker, port)


    ## @brief Stop listening and return every topic seen, sorted. Safe to call when idle.
    def stop(self) -> list[str]:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None
        with self._lock:
            return sorted(self._topics)


    ## @brief Whether the broker accepted the scan's connection — lets the caller tell
    ## "nothing published" apart from "never connected".
    def connected(self) -> bool:
        return self._connected




    ## @brief paho callback: subscribe to every topic ("#") once the broker accepts the connection.
    def _on_connect(self, client, userdata, connect_flags, reason_code, properties):
        if reason_code.is_failure:
            self._log.warning("Topic scan connection failed. Code: %s", reason_code)
            return
        self._connected = True
        client.subscribe("#")


    ## @brief paho callback (network thread): record the message's topic.
    def _on_message(self, client, userdata, msg):
        with self._lock:
            self._topics.add(msg.topic)


## @brief Expand concrete topics into the subscribe filters a user would plausibly pick:
## every topic itself plus a "/#" wildcard for each of its parent levels.
## e.g. "diyPressoOne/state/A1B2" -> "diyPressoOne/#", "diyPressoOne/state/#",
## "diyPressoOne/state/A1B2".
def subscribe_candidates(topics: list[str]) -> list[str]:
    candidates: set[str] = set()
    for topic in topics:
        candidates.add(topic)
        levels = topic.split('/')
        for depth in range(1, len(levels)):
            candidates.add('/'.join(levels[:depth]) + '/#')
    return sorted(candidates)
