# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all processing modules right of the internal dict contract.

from PySide6.QtCore import QObject, Signal, QSettings
from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
from ppc.managers.module_loader import ModuleLoader
from PySide6.QtWidgets import QMenu

_PROCESSOR_DEFAULTS = ["csv_writer", "data_filter"]
_PROCESSOR_CONFIG   = {"data_filter": {"field": "t_act", "min_val": 0.0, "max_val": 130.0}}


## @brief Owns and manages all active Processors in two stages.
## Stage 1 receives raw dicts; processors with filterOutput are wired to stage 2.
## Stage 2 receives conditioned data (e.g. plot). Currently empty — Plot lives in MainWindow.
## @ingroup managers
class ProcessingManager(QObject):

    filterOutput = Signal(str, float, float)  ##< Forwarded from stage-1 filter: (field, timestamp, value)

    ## @brief Instantiate the active stage-1 processors from QSettings (modules/processors).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
        active = s.value("modules/processors", _PROCESSOR_DEFAULTS)
        if isinstance(active, str):
            active = [active]
        self._stage1 = ModuleLoader.instantiate('ppc.processors', active, _PROCESSOR_CONFIG)
        self._stage2 = []
        self._wire()

    ## @brief Forward each stage-1 filter's output to ProcessingManager.filterOutput, and connect
    ## it to every stage-2 processor's process().
    ## @warning The stage1→stage2 connection is an unconditional broadcast — same smell T082
    ## removed from Filter→Plot, just one level down. Currently inert because _stage2 is always
    ## empty. Likely resolution is not a local fix: once T082's planned Wiring/Broker class takes
    ## over routing generally, stage1/stage2 itself may be superseded rather than patched here —
    ## see the T082 design sketch in the logbook before adding field-matching to this loop.
    def _wire(self):
        for p in self._stage1:
            if hasattr(p, 'filterOutput'):
                p.filterOutput.connect(self.filterOutput)
                for s in self._stage2:
                    p.filterOutput.connect(s.process)

    def process(self, data: dict):
        for p in self._stage1:
            p.process(data)

    ## @brief Return stage-1 processors that declare a single output field via get_field()
    ## (i.e. Filters, not unconditional sinks like QtCsvWriter).
    ## @note Used by ModuleManager to wire each Filter directly to the widgets that need its
    ## field, instead of broadcasting filterOutput to every widget (T082).
    def get_field_producers(self) -> list:
        return [p for p in self._stage1 if hasattr(p, 'get_field')]

    ## @brief Wrap each processor's QMenu under a parent "Processing" menu.
    ## @return [] if no processor contributed a menu, to avoid an empty menu bar entry.
    def collect_menus(self) -> list:
        parent = QMenu("Processing")
        for p in self._stage1 + self._stage2:
            if hasattr(p, 'get_menu') and (m := p.get_menu()) is not None:
                parent.addMenu(m)
        return [parent] if not parent.isEmpty() else []
