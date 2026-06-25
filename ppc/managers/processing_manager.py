# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all processing modules right of the internal dict contract.

from PySide6.QtCore import QObject, Signal, QSettings
from ppc.managers.settings import QSETTINGS_ORG, QSETTINGS_APP
from ppc.managers.module_loader import ModuleLoader
from ppc.config import PROCESSOR_DEFAULTS, PROCESSOR_CONFIG
from PySide6.QtWidgets import QMenu


## @brief Owns and manages all active Processors.
## Receives raw dicts from ConnectorManager via process(); filters forward conditioned
## data via filterOutput. Cross-domain wiring (Filter→Plot, Input→Connector) is handled
## by Wiring, not here.
## @ingroup managers
class ProcessingManager(QObject):

    filterOutput = Signal(str, float, float)  ##< Forwarded from each filter: (field, timestamp, value)

    ## @brief Instantiate the active processors from QSettings (modules/processors).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = QSettings(QSETTINGS_ORG, QSETTINGS_APP)
        active = s.value("modules/processors", PROCESSOR_DEFAULTS)
        if isinstance(active, str):
            active = [active]
        self._processors = ModuleLoader.instantiate('ppc.processors', active, PROCESSOR_CONFIG)
        for p in self._processors:
            if hasattr(p, 'filterOutput'):
                p.filterOutput.connect(self.filterOutput)

    def process(self, data: dict):
        for p in self._processors:
            p.process(data)

    ## @brief Return processors that declare a single output field via get_field().
    def get_field_producers(self) -> list:
        return [p for p in self._processors if hasattr(p, 'get_field')]

    ## @brief Return field producers keyed by their declared field name.
    ## Used by Wiring to look up a producer by field when resolving the connection table.
    def get_producers_by_field(self) -> dict:
        return {p.get_field(): p for p in self.get_field_producers()}

    ## @brief Wrap each processor's QMenu under a parent "Processing" menu.
    ## @return [] if no processor contributed a menu, to avoid an empty menu bar entry.
    def collect_menus(self) -> list:
        parent = QMenu("Processing")
        for p in self._processors:
            if hasattr(p, 'get_menu') and (m := p.get_menu()) is not None:
                parent.addMenu(m)
        return [parent] if not parent.isEmpty() else []
