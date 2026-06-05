# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all processing modules right of the internal dict contract.

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu

from ppc.controllers.filters.Qt_data_filter import QtDataFilter
from ppc.fileIO.Qt_csv_writer import QtCsvWriter


## @brief Owns and manages all active Processors in two stages.
## Stage 1 receives raw dicts; processors with filterOutput are wired to stage 2.
## Stage 2 receives conditioned data (e.g. plot). Currently empty — Plot lives in MainWindow.
class ProcessingManager(QObject):

    filterOutput = Signal(str, float, float)  ##< Forwarded from stage-1 filter: (field, timestamp, value)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stage1 = [QtCsvWriter(), QtDataFilter("t_act", 0.0, 130.0)]
        self._stage2 = []
        self._wire()

    def _wire(self):
        for p in self._stage1:
            if hasattr(p, 'filterOutput'):
                p.filterOutput.connect(self.filterOutput)
                for s in self._stage2:
                    p.filterOutput.connect(s.process)

    def process(self, data: dict):
        for p in self._stage1:
            p.process(data)

    def collect_menus(self) -> list:
        parent = QMenu("Processing")
        for p in self._stage1 + self._stage2:
            if hasattr(p, 'get_menu') and (m := p.get_menu()) is not None:
                parent.addMenu(m)
        return [parent] if not parent.isEmpty() else []
