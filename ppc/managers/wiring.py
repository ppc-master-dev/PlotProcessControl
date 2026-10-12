# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Mediator that resolves cross-domain signal connections.

import logging
from ppc.managers.connector_manager import ConnectorManager
from ppc.managers.processing_manager import ProcessingManager
from ppc.managers.ui_element_manager import UiElementManager


## @brief Mediator between ConnectorManager, ProcessingManager and UiElementManager.
## resolve() establishes the two cross-domain connections that neither manager owns alone:
## - Filter (Processing) → UI element: driven by the subscription table from UiElementManager
##   (get_subscriptions()); each element connects to every filter whose field(s) it declared —
##   one element can show several fields (e.g. two curves on one QtPlotTemplate).
## - Input (UI) → Connector: every input widget's valueOutput fans out to ConnectorManager.send(),
##   which routes to only the connector(s) whose accepts_tag() accepts that tag.
## Intra-domain connections (dataReady→process, connectionStatus, filterOutput forwarding)
## remain in ModuleManager._wire() as plain Facade passthroughs — they don't cross domains.
## Supports live re-wiring: call reset() then resolve() after a subscription change.
## @ingroup managers
class Wiring:

    ## @param connectors The active ConnectorManager.
    ## @param processing The active ProcessingManager.
    ## @param ui         The active UiElementManager.
    def __init__(self, connectors: ConnectorManager, processing: ProcessingManager, ui: UiElementManager):
        self._connectors  = connectors
        self._processing  = processing
        self._ui          = ui
        self._connections: list[tuple] = []
        self._log = logging.getLogger('ppc.wiring')




    ## @brief Disconnect all previously established cross-domain connections.
    def reset(self):
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except RuntimeError:
                pass
        self._connections.clear()


    ## @brief Connect all cross-domain signal paths using the declared subscription table.
    ## @note No-op with a warning if called while connections from a previous resolve() are
    ## still live — without this guard, a second resolve() without reset() in between would
    ## duplicate every Qt signal connection, firing each slot multiple times per emission.
    def resolve(self):
        if self._connections:
            self._log.warning("resolve() called with %d live connections already established — "
                               "call reset() first; skipping to avoid duplicate connections",
                               len(self._connections))
            return

        producers = self._processing.get_producers_by_field()
        elements  = self._ui.get_elements()

        for ui_key, fields in self._ui.get_subscriptions().items():
            if ui_key not in elements:
                continue
            for field in fields:
                if field not in producers:
                    # Only Filter outputs reach UI elements — without this, a subscribed field
                    # nobody filters just never shows up, with no trace of why.
                    self._log.warning("'%s' subscribes to '%s', but no active Filter produces it",
                                      ui_key, field)
                    continue
                producer, element = producers[field], elements[ui_key]
                # A persisted subscription can outlive a Filter swap on the same field, e.g.
                # a plot still subscribed after its field became a Text Filter.
                if producer.output_type not in element.accepted_samples:
                    self._log.warning("'%s' subscribes to '%s', but cannot display %s",
                                      ui_key, field, producer.output_type.__name__)
                    continue
                signal = producer.filterOutput
                slot   = element.on_field_sample
                signal.connect(slot)
                self._connections.append((signal, slot))

        for w in self._ui.get_input_widgets():
            w.valueOutput.connect(self._connectors.send)
            self._connections.append((w.valueOutput, self._connectors.send))




    ## @brief Return the fields currently produced by active Filters whose output is one of
    ## accepted_samples, sorted for stable dialog ordering — the selection list behind the UI
    ## elements' "Subscribe to..." dialogs. A Filter with no field set yet produces nothing to
    ## subscribe to and is left out.
    ## @param accepted_samples The asking element's own accepted_samples.
    ## @note Pure passthrough to ProcessingManager, which already owns this data via
    ## get_producers_by_field() — Wiring doesn't track it itself, just exposes it at the one
    ## place a UI widget already has a reference to (see set_wiring()).
    def get_available_filter_fields(self, accepted_samples: tuple[type, ...]) -> list[str]:
        producers = self._processing.get_producers_by_field()
        return sorted(f for f, p in producers.items() if f and p.output_type in accepted_samples)


    ## @brief Return every field name ever seen arriving from a Connector, sorted for stable
    ## dialog ordering — the selection list behind QtDataFilter's "Set Field..." dialog.
    ## @note Pure passthrough to ProcessingManager.get_known_incoming_fields() — same reasoning
    ## as get_available_filter_fields().
    def get_available_connector_fields(self) -> list[str]:
        return sorted(self._processing.get_known_incoming_fields())
