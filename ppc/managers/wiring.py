# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Mediator that resolves cross-domain signal connections.

from ppc.managers.connector_manager import ConnectorManager
from ppc.managers.processing_manager import ProcessingManager
from ppc.managers.ui_element_manager import UiElementManager

## @brief Mediator between ConnectorManager, ProcessingManager and UiElementManager.
## resolve() establishes the two cross-domain connections that neither manager owns alone:
## - Filter (Processing) → UI element: driven by the subscription table from UiElementManager
##   (get_subscriptions()); each element connects only to the filter whose field it declared.
## - Input (UI) → Connector: every input widget's valueOutput fans out to ConnectorManager.send().
##   Tag-to-connector gating is not resolved here — ConnectorManager.send() still broadcasts (T087).
## Intra-domain connections (dataReady→process, connectionStatus, filterOutput forwarding)
## remain in ModuleManager._wire() as plain Facade passthroughs — they don't cross domains.
## Supports live re-wiring: call reset() then resolve() after a subscription change.
## @ingroup managers
class Wiring:

    def __init__(self, connectors: ConnectorManager, processing: ProcessingManager, ui: UiElementManager):
        self._connectors  = connectors
        self._processing  = processing
        self._ui          = ui
        self._connections: list[tuple] = []

    ## @brief Disconnect all previously established cross-domain connections.
    def reset(self):
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except RuntimeError:
                pass
        self._connections.clear()

    ## @brief Connect all cross-domain signal paths using the declared subscription table.
    def resolve(self):
        producers = self._processing.get_producers_by_field()
        elements  = self._ui.get_elements()

        for ui_key, field in self._ui.get_subscriptions().items():
            if field not in producers or ui_key not in elements:
                continue
            signal = producers[field].filterOutput
            slot   = elements[ui_key].replot
            signal.connect(slot)
            self._connections.append((signal, slot))

        for w in self._ui.get_input_widgets():
            w.valueOutput.connect(self._connectors.send)
            self._connections.append((w.valueOutput, self._connectors.send))
