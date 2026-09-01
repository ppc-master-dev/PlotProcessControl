# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all processing modules right of the internal dict contract.

import logging
from typing import Protocol
from PySide6.QtCore import QObject, SignalInstance
from ppc.platform.app_identity import app_settings, settings_list
from ppc.managers.module_loader import ModuleLoader
from ppc.config import PROCESSOR_DEFAULTS, PROCESSOR_CONFIG
from ppc.contracts import FieldSample, ContractPayload
from PySide6.QtWidgets import QMenu


## @brief Structural shape Wiring needs from a field-producing Processor — filterOutput to
## connect the signal, get_field() to know which field it produces.
## @note Deliberately a Protocol, not a shared base class: Processor's ABC is Qt-free and
## inherited by Atomic subclasses too (SignalFilter, InfluxCsvWriter) — declaring a Qt Signal
## there would couple every Atomic Processor to PySide6. Lives here, not in contracts.py, for
## the same reason: contracts.py is imported by Atomic code and must stay Qt-free.
class FieldProducer(Protocol):
    filterOutput: SignalInstance
    def get_field(self) -> str: ...


## @brief Owns and manages all active Processors.
## Receives ContractPayloads from ConnectorManager via process() and fans out to all
## active Processors (splitter variant of Pipes and Filters). Cross-domain wiring
## (Filter→Plot, Input→Connector) is handled by Wiring via get_producers_by_field().
## @ingroup managers
class ProcessingManager(QObject):

    ## @brief Instantiate the active processors from QSettings (modules/processors).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = app_settings()
        active = settings_list(s, "modules/processors", PROCESSOR_DEFAULTS)
        self._processors = ModuleLoader.instantiate('ppc.processors', active, PROCESSOR_CONFIG)
        self._log = logging.getLogger('ppc.processing_manager')

    ## @brief Fan out one ContractPayload to every active processor.
    ## @note Guards the bus boundary once here rather than in each processor: a record missing
    ## 'time' or carrying no fields at all is dropped with a warning before it reaches anyone.
    def process(self, data: ContractPayload):
        if 'time' not in data or len(data) < 2:
            self._log.warning("ContractPayload missing minimum required keys "
                               "('time' + at least one field): %s", data)
            return
        for p in self._processors:
            p.process(data)

    ## @brief Return processors that produce FieldSample output (output_type is FieldSample).
    def get_field_producers(self) -> list:
        return [p for p in self._processors if p.output_type is FieldSample]

    ## @brief Return field producers keyed by their declared field name.
    ## Used by Wiring to look up a producer by field when resolving the connection table.
    ## @note Logs a warning if two active processors declare the same field — the second
    ## silently wins in the returned dict, which would otherwise starve the first one's
    ## subscribers of updates with no trace of why.
    def get_producers_by_field(self) -> dict[str, FieldProducer]:
        producers: dict[str, FieldProducer] = {}
        for p in self.get_field_producers():
            field = p.get_field()
            if field in producers:
                self._log.warning(
                    "duplicate field producer for '%s': %r overwrites %r",
                    field, p, producers[field]
                )
            producers[field] = p
        return producers

    ## @brief Wrap each processor's QMenu under a parent "Processing" menu.
    ## @return [] if no processor contributed a menu, to avoid an empty menu bar entry.
    def collect_menus(self) -> list:
        parent = QMenu("Processing")
        for p in self._processors:
            if hasattr(p, 'get_menu') and (m := p.get_menu()) is not None:
                parent.addMenu(m)
        return [parent] if not parent.isEmpty() else []
