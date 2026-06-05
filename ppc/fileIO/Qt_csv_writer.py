# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper for InfluxCsvWriter. Provides the process() slot and get_menu() interface.

import logging
from PySide6.QtCore import QObject
from ppc.core.processor import Processor
from ppc.fileIO.influx_csv_writer import InfluxCsvWriter


## @brief Qt-facing wrapper around InfluxCsvWriter.
## Owns the Processor instance, provides logging and the get_menu() hook for ModuleManager.
class QtCsvWriter(QObject, Processor):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._writer = InfluxCsvWriter()
        self._log = logging.getLogger('ppc.csv_writer')

    def process(self, data: dict):
        try:
            self._writer.process(data)
        except Exception as e:
            self._log.error("csv write failed: %s", e)

    def get_menu(self):
        return None
