# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Serial pipeline — composes SerialController with the shared Pipeline base. Qt-free.

from ppc.connectors.atomic.serial import SerialController
from ppc.connectors.atomic.pipeline import Pipeline


## @brief Wires SerialController into the shared receive/send unit. Outgoing tag/value pairs
## are serialized and written to the port. No Qt dependency.
## @ingroup connectors
class SerialPipeline(Pipeline):

    ## Narrows the base's untyped transport to the concrete controller, so pyright checks the
    ## protocol-specific send() call and pyreverse draws the Pipeline → Controller link.
    _transport: SerialController

    ## @brief Compose a fresh SerialController into the shared Pipeline base.
    ## @param measurement Forwarded to the shared Pipeline base — see InfluxBuilder's own note.
    def __init__(self, measurement: str):
        super().__init__(SerialController(), "serial_pipeline", measurement)

    ## @brief Serialize a tag/value pair via InfluxBuilder and write it to the serial port.
    def send(self, tag: str, value: float):
        payload = self._builder.set(tag, value).build()
        self._builder.reset()
        self._log.debug("Sent: %s", payload)
        self._transport.send(payload)
