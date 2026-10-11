# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Shared base for the per-protocol Atomic pipelines. Qt-free.

import logging
from ppc.connectors.atomic.influx_parser import InfluxParser
from ppc.connectors.atomic.influx_builder import InfluxBuilder


## @brief Wires a transport (MqttController/SerialController) with InfluxParser and
## InfluxBuilder into a receive/send unit. Output callback delivers parsed dicts.
## @note Not a formal contract like Connector/Processor's ABCs — there is no Entry-Points-based
## extensibility here, just two concrete subclasses (MqttPipeline, SerialPipeline) sharing
## identical wiring around a different transport. A plain base is enough; no __init_subclass__
## enforcement needed.
## @ingroup connectors
class Pipeline:

    ## @param transport A controller exposing set_output_callback/set_status_callback/
    ## set_settings/get_settings/start_connection/stop_connection (MqttController or
    ## SerialController) — send() stays subclass-specific, its signature differs per protocol.
    ## @param log_name Logger suffix, e.g. "mqtt_pipeline" / "serial_pipeline".
    ## @param measurement Measurement name for outgoing InfluxBuilder payloads (see
    ## InfluxBuilder's own note) — required, sourced from config.py's CONNECTOR_CONFIG.
    def __init__(self, transport, log_name: str, measurement: str):
        self._transport = transport
        self._parser  = InfluxParser()
        self._builder = InfluxBuilder(measurement)
        self._output_callback = None
        self._log = logging.getLogger(f'ppc.{log_name}')
        self._transport.set_output_callback(self._on_raw)




    ## @brief Register a callback invoked on every successfully parsed message: cb(data: dict).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._transport.set_status_callback(cb)




    ## @brief Forward connection settings to the transport.
    def set_settings(self, **kwargs):
        self._transport.set_settings(**kwargs)

    ## @brief Return current connection settings from the transport.
    def get_settings(self) -> dict:
        return self._transport.get_settings()




    ## @brief Open the connection and start the transport's receive loop.
    def start_connection(self):
        self._transport.start_connection()

    ## @brief Stop the transport's receive loop and close the connection.
    def stop_connection(self):
        self._transport.stop_connection()




    ## @brief Parse one raw payload; forward the result via the output callback on success,
    ## log and drop it on parse failure.
    def _on_raw(self, payload: str):
        result = self._parser.parse(payload)
        if result:
            if self._output_callback:
                self._output_callback(result)
        else:
            self._log.error("Parse failed: %s", payload)
