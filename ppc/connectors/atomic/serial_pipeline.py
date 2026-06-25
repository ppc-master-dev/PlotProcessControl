# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Serial pipeline — composes SerialController, InfluxParser and InfluxBuilder. Qt-free.

import logging
from ppc.connectors.atomic.serial import SerialController
from ppc.connectors.atomic.influx_parser import InfluxParser
from ppc.connectors.atomic.influx_builder import InfluxBuilder


## @brief Wires SerialController, InfluxParser and InfluxBuilder into a single receive/send unit.
## Output callback delivers parsed dicts; outgoing tag/value pairs are serialized and written to
## the port. No Qt dependency.
## @ingroup connectors
class SerialPipeline:

    def __init__(self):
        self._serial  = SerialController()
        self._parser  = InfluxParser()
        self._builder = InfluxBuilder()
        self._output_callback = None
        self._log = logging.getLogger('ppc.serial_pipeline')
        self._serial.set_output_callback(self._on_raw)

    ## @brief Register a callback invoked on every successfully parsed message: cb(data: dict).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._serial.set_status_callback(cb)

    ## @brief Forward port/baudrate settings to SerialController.
    def set_settings(self, **kwargs):
        self._serial.set_settings(**kwargs)

    ## @brief Return current port settings from SerialController.
    def get_settings(self) -> dict:
        return self._serial.get_settings()

    ## @brief Open the serial port and start the read loop thread.
    def start_connection(self):
        self._serial.start_connection()

    ## @brief Stop the read loop thread and close the serial port.
    def stop_connection(self):
        self._serial.stop_connection()

    ## @brief Serialize a tag/value pair via InfluxBuilder and write it to the serial port.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s", payload)
        self._serial.send(payload)

    ## @brief Parse one raw payload; forward the result via the output callback on success,
    ## log and drop it on parse failure.
    def _on_raw(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            if self._output_callback:
                self._output_callback(result)
        else:
            self._log.error("Parse failed: %s", payload)
