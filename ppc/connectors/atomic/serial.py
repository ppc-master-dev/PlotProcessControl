# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Serial connection Atomic — reads line-delimited payloads via pyserial. Qt-free.

import serial
import threading
import logging


## @brief Reads newline-delimited payloads from a serial port in a background thread.
## Delivers each line via a registerable output callback; no Qt dependency.
## @note The output/status callbacks run on the reader thread, not the caller's thread. Registered
## callbacks must hand off to the main/Qt thread themselves (see SerialConnector's QueuedConnection signals).
## @ingroup connectors
class SerialController:
    ## @brief Construct with default port/baudrate; the reader thread does not start until
    ## start_connection() is called.
    def __init__(self):
        self._port     = "/dev/ttyACM0"
        self._baudrate = 115200
        self._output_callback = None
        self._status_callback = None
        self._serial  = None
        self._thread  = None
        self._stop    = threading.Event()
        self._log     = logging.getLogger('ppc.serial')




    ## @brief Register a callback invoked on every incoming line: cb(payload: str).
    def set_output_callback(self, cb):
        self._output_callback = cb

    ## @brief Register a callback invoked on connect/disconnect: cb(name: str, connected: bool).
    def set_status_callback(self, cb):
        self._status_callback = cb




    ## @brief Open the serial port and start the reader thread.
    def start_connection(self):
        try:
            self._serial = serial.Serial(self._port, self._baudrate, timeout=1)
            self._stop.clear()
            self._thread = threading.Thread(target=self._read_loop, daemon=True)
            self._thread.start()
            self._log.info("Opened %s @ %d baud", self._port, self._baudrate)
            if self._status_callback:
                self._status_callback("Serial", True)
        except serial.SerialException as e:
            self._log.error("Failed to open %s: %s", self._port, e)
            if self._status_callback:
                self._status_callback("Serial", False)


    ## @brief Stop the reader thread and close the serial port.
    def stop_connection(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        if self._serial and self._serial.is_open:
            self._serial.close()
        self._log.info("Closed %s", self._port)
        if self._status_callback:
            self._status_callback("Serial", False)




    ## @brief Write a payload line to the serial port. No-op if the port is not open.
    ## @param payload Raw payload string; a newline is appended to match the reader's readline().
    def send(self, payload: str):
        if self._serial and self._serial.is_open:
            self._serial.write((payload + "\n").encode("utf-8"))
        else:
            self._log.warning("Cannot send, port not open: %s", self._port)




    ## @brief Update connection settings. Omitted parameters are left unchanged.
    def set_settings(self, port=None, baudrate=None):
        if port is not None:
            self._port = port
        if baudrate is not None:
            self._baudrate = baudrate

    ## @brief Return current settings as a dict.
    def get_settings(self) -> dict:
        return {"port": self._port, "baudrate": self._baudrate}




    ## @brief Reader thread body. Runs until stop_connection() sets the stop event, or until
    ## a SerialException ends the loop early (e.g. device unplugged).
    def _read_loop(self):
        while not self._stop.is_set():
            try:
                assert self._serial is not None
                line = self._serial.readline()
                if line:
                    payload = line.decode("utf-8", errors="replace").strip()
                    if payload and self._output_callback:
                        self._output_callback(payload)
            except serial.SerialException as e:
                self._log.error("Read error: %s", e)
                if self._status_callback:
                    self._status_callback("Serial", False)
                break
