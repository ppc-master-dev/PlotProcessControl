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
from ppc.contracts import FieldSample, TextSample, ContractPayload
from PySide6.QtWidgets import QMenu


## @brief Structural shape Wiring needs from a field-producing Processor — filterOutput to
## connect the signal, get_field() to know which field it produces, output_type to know which
## UI elements can take it.
## @note Deliberately a Protocol, not a shared base class: Processor's ABC is Qt-free and
## inherited by Atomic subclasses too (SignalFilter, InfluxCsvWriter) — declaring a Qt Signal
## there would couple every Atomic Processor to PySide6. Lives here, not in contracts.py, for
## the same reason: contracts.py is imported by Atomic code and must stay Qt-free.
class FieldProducer(Protocol):
    filterOutput: SignalInstance
    output_type: type
    ## @brief Return the field name this producer emits via filterOutput.
    def get_field(self) -> str: ...


## @brief Owns and manages all active Processors.
## Receives ContractPayloads from ConnectorManager via process() and fans out the same
## payload, unconditionally, to every active Processor (Pipes and Filters, POSA Vol. 1).
## Cross-domain wiring (Filter→Plot, Input→Connector) is handled by Wiring via
## get_producers_by_field().
## @ingroup managers
class ProcessingManager(QObject):

    ## @brief Instantiate the active processor instances from QSettings ("processors/instances").
    ## @note Several instances can share one type (e.g. two QtDataFilter instances
    ## filtering different fields) — the persisted form is a list of {key, type} pairs, not a
    ## flat list of type keys like ConnectorManager/UiElementManager still use. Falls back to
    ## one default instance per PROCESSOR_DEFAULTS type (key == type) if nothing is persisted
    ## yet, and — unlike settings_list()'s in-memory-only fallback elsewhere — writes that
    ## seed straight back to QSettings.
    ## @note Found the hard way on an existing installation: ModuleRegistry.check_first_run()
    ## gates entirely on "modules/connectors" existing, so an install that predates instances never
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
        self._menu = QMenu(self.tr("Processing"))  ##< Persistent — kept alive across add_instance()/
        ## remove_instance() so ModuleManager only ever adds one "Processing" QAction to the
        ## "PPC" menu; its content is refreshed in place (see _refresh_menu()) instead of the
        ## whole submenu needing to be rebuilt and re-added by whoever collects menus. Left
        ## unpopulated here rather than refreshed eagerly — collect_menus() does the first
        ## refresh, same as before add_instance()/remove_instance() existed; calling
        ## get_menu() on every active processor this early would need every processor mock in
        ## the test suite's shared `manager` fixture to return a real QMenu, not just the ones
        ## that opt into menu-related assertions.




    # ── Settings ──────────────────────────────────────────────────────────────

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




    # ── Live instances ────────────────────────────────────────────────────────

    ## @brief Instantiate and register one new Processor instance at runtime — the live
    ## counterpart to the instance list __init__ bootstraps from.
    ## @note load_settings() runs right after construction, same ordering __init__ uses:
    ## ModuleRegistry's "Add ..." dialog already wrote the chosen bootstrap kwargs straight to
    ## this instance's own QSettings group (keyed by `key`) before emitting processorAdded —
    ## construction alone would only apply the type's generic PROCESSOR_CONFIG defaults.
    ## @return The new instance, or None if type_ isn't a registered Entry Point.
    def add_instance(self, key: str, type_: str):
        new = ModuleLoader.instantiate_instances(
            'ppc.processors', [{"key": key, "type": type_}], PROCESSOR_CONFIG)
        if not new:
            return None
        p = new[0]
        p.load_settings(app_settings())
        self._processors.append(p)
        self._refresh_menu()
        return p


    ## @brief Remove and return one Processor instance by its settings key — the live
    ## counterpart to dropping it from "processors/instances".
    ## @return The removed instance, or None if no active instance has that key.
    def remove_instance(self, key: str):
        for i, p in enumerate(self._processors):
            if getattr(p, '_module_key', None) == key:
                removed = self._processors.pop(i)
                self._refresh_menu()
                return removed
        return None




    # ── Data flow ─────────────────────────────────────────────────────────────

    ## @brief Fan out one ContractPayload to every active processor.
    ## @note Guards the bus boundary once here rather than in each processor: a record missing
    ## 'time' or carrying no fields at all is dropped with a warning before it reaches anyone.
    ## @note Each processor is isolated from the others: an exception in one is logged with its
    ## traceback and the record still reaches every processor after it.
    def process(self, data: ContractPayload):
        if 'time' not in data or len(data) < 2:
            self._log.warning("ContractPayload missing minimum required keys "
                               "('time' + at least one field): %s", data)
            return
        self._known_fields |= data.keys() - {'time'}
        for p in self._processors:
            try:
                p.process(data)
            except Exception:
                self._log.exception("processor %r failed on %s", p, data)




    # ── Queries ───────────────────────────────────────────────────────────────

    ## @brief Return all active processor instances, for ModuleManager to wire configChanged.
    def get_processors(self) -> list:
        return self._processors


    ## @brief Return every field name ever seen in a valid ContractPayload, 'time' excluded.
    ## @note Empty until the first record arrives — a Filter's field-selection dialog falls
    ## back to free text when this is empty (nothing to choose from yet).
    def get_known_incoming_fields(self) -> set[str]:
        return set(self._known_fields)


    ## @brief Return processors that produce a single resolved field (FieldSample or TextSample).
    def get_field_producers(self) -> list:
        return [p for p in self._processors if p.output_type in (FieldSample, TextSample)]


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




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return the persistent "Processing" QMenu — always the same object, so
    ## ModuleManager only ever adds it to "PPC" once — its content can change live after
    ## startup, unlike before.
    def collect_menus(self) -> list:
        self._refresh_menu()
        return [self._menu]


    ## @brief Re-apply the translated menu title and rebuild the content, whose entries are
    ## created translated on every build — called on a runtime language change.
    def retranslate_menu(self):
        self._menu.setTitle(self.tr("Processing"))
        self._refresh_menu()


    ## @brief Rebuild the "Processing" menu's content from the current processor list. Called
    ## at construction and again on every add_instance()/remove_instance() — eager, not
    ## lazy-on-open, since the menu is hidden via menuAction().setVisible() when empty and a
    ## hidden QMenu can never fire its own aboutToShow to refresh itself lazily.
    ## @note Calls each processor's get_menu() again on every refresh, not just once at
    ## startup — QtDataFilter documents this rebuild-per-call convention itself (see its
    ## __init__ comment on self._menu): a rename's retitle-on-rename logic always targets
    ## whichever menu instance get_menu() most recently created, regardless of how often
    ## this method calls it.
    def _refresh_menu(self):
        self._menu.clear()
        for p in self._processors:
            if (m := p.get_menu()) is not None:
                self._menu.addMenu(m)
        self._menu.menuAction().setVisible(not self._menu.isEmpty())
