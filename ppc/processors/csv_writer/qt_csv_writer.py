# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper for InfluxCsvWriter. Provides the process() slot and get_menu() interface.

import logging
from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QDesktopServices, QAction
from PySide6.QtWidgets import QMenu
from ppc.processors.abc.processor import Processor
from ppc.processors.atomic.influx_csv_writer import InfluxCsvWriter


## @brief Qt-facing wrapper around InfluxCsvWriter.
## Owns the Processor instance, provides logging and the get_menu() hook for ModuleManager.
## @ingroup processing
class QtCsvWriter(QObject, Processor):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._writer = InfluxCsvWriter()
        self._log = logging.getLogger('ppc.csv_writer')

    ## @brief Forward one record to InfluxCsvWriter.
    ## @note Never raises — write failures are logged and the record is dropped.
    def process(self, data: dict):
        try:
            self._writer.process(data)
        except Exception as e:
            self._log.error("csv write failed: %s", e)

    def get_menu(self) -> QMenu:
        menu = QMenu("CSV Writer")
        act = QAction("Open Output Folder", menu)
        act.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self._writer.data_history))
            )
        )
        menu.addAction(act)
        return menu
