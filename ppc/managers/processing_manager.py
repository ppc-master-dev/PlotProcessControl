# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all processing modules right of the internal dict contract.

import logging
from typing import Protocol
from PySide6.QtCore import QObject, SignalInstance
from ppc.platform.app_identity import app_settings, read_instances, write_instances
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
    ## @brief Return the field name this producer emits via filterOutput.
    def get_field(self) -> str: ...


## @brief Owns and manages all active Processors.
## Receives ContractPayloads from ConnectorManager via process() and fans out to all
## active Processors (splitter variant of Pipes and Filters). Cross-domain wiring
## (Filter→Plot, Input→Connector) is handled by Wiring via get_producers_by_field().
## @ingroup managers
class ProcessingManager(QObject):

    ## @brief Instantiate the active processor instances from QSettings ("processors/instances").
    ## @note T089: several instances can share one type (e.g. two QtDataFilter instances
    ## filtering different fields) — the persisted form is a list of {key, type} pairs, not a
    ## flat list of type keys like ConnectorManager/UiElementManager still use. Falls back to
    ## one default instance per PROCESSOR_DEFAULTS type (key == type) if nothing is persisted
    ## yet, and — unlike settings_list()'s in-memory-only fallback elsewhere — writes that
    ## seed straight back to QSettings.
    ## @note Found the hard way on an existing installation: ModuleRegistry.check_first_run()
    ## gates entirely on "modules/connectors" existing, so an install that predates T089 never
    ## re-runs it and "processors/instances" is never written by that path. Without persisting
    ## the fallback here, the first "Add ..." in the Modules menu reads the true (empty) list,
    ## appends just the new instance, and silently drops every implicit default — csv_writer
    ## included — since they only ever existed in this constructor's local variable.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = app_settings()
        instances = read_instances(s, "processors/instances")
        if not instances:
            instances = [{"key": t, "type": t} for t in PROCESSOR_DEFAULTS]
            write_instances(s, "processors/instances", instances)
        self._processors = ModuleLoader.instantiate_instances(
            'ppc.processors', instances, PROCESSOR_CONFIG)
        self._log = logging.getLogger('ppc.processing_manager')
        self._known_fields: set[str] = set()  ##< Union of field names ever seen in process() —
        ## lets a Filter's "Set Field..." dialog offer a selection instead of free text.

    ## @brief Read every processor's own persisted settings and apply them.
    ## @note Must run before Wiring's first resolve() — a processor's get_field() may change
    ## here (see QtDataFilter), and resolve() connects by whatever get_field() returns at
    ## that moment. Mirrors ConnectorManager.load_settings(), but no auto-open equivalent:
    ## Processors have no analogous "start doing something" side effect.
    def load_settings(self):
        s = app_settings()
        for p in self._processors:
            p.load_settings(s)

    ## @brief Write every processor's current settings to QSettings.
    ## @note Called on any single processor's configChanged, same "just save everything"
    ## approach UiElementManager.save_subscriptions() already uses for subscriptions.
    def save_settings(self):
        s = app_settings()
        for p in self._processors:
            p.save_settings(s)

    ## @brief Return all active processor instances, for ModuleManager to wire configChanged.
    def get_processors(self) -> list:
        return self._processors

    ## @brief Fan out one ContractPayload to every active processor.
    ## @note Guards the bus boundary once here rather than in each processor: a record missing
    ## 'time' or carrying no fields at all is dropped with a warning before it reaches anyone.
    def process(self, data: ContractPayload):
        if 'time' not in data or len(data) < 2:
            self._log.warning("ContractPayload missing minimum required keys "
                               "('time' + at least one field): %s", data)
            return
        self._known_fields |= data.keys() - {'time'}
        for p in self._processors:
            p.process(data)

    ## @brief Return every field name ever seen in a valid ContractPayload, 'time' excluded.
    ## @note Empty until the first record arrives — a Filter's field-selection dialog falls
    ## back to free text when this is empty (nothing to choose from yet).
    def get_known_incoming_fields(self) -> set[str]:
        return set(self._known_fields)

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
