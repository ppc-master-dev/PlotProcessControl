# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Facade over ConnectorManager and ProcessingManager.

## @defgroup managers Managers
## @brief How the Manager layer is built: one Manager per group (Connectors, Processing, UI),
## plus ModuleManager as the outer Facade that MainWindow talks to.
##
## ConnectorManager, ProcessingManager, and UiElementManager each own the active instances of
## their group (instantiated via ModuleLoader from QSettings/Entry Points) and expose a uniform
## surface (collect_menus(), contribute_to_statusbar()) regardless of which concrete modules are
## active. ModuleManager composes all three; MainWindow only sees ModuleManager.
##
## Cross-domain signal connections (Filter→Plot, Input→Connector) are resolved by the Wiring
## Mediator; intra-domain passthroughs (dataReady→process, connectionStatus, filterOutput)
## stay in ModuleManager._wire(). The send path (Input→Connector) is still a broadcast —
## ConnectorManager.send() fans out to every active connector. Tag→Connector gating deferred (T087).
##
## @todo ModuleRegistry's module selection still requires an app restart to take effect
## ("Restart required to apply changes"). Planned direction: replace the static Registry with
## a Factory that can swap modules live — ModuleManager.unload() is the teardown hook reserved
## for that, currently unused.

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu

from ppc.managers.connector_manager import ConnectorManager
from ppc.managers.processing_manager import ProcessingManager
from ppc.managers.ui_element_manager import UiElementManager
from ppc.managers.module_registry import ModuleRegistry
from ppc.managers.wiring import Wiring


## @brief Outer facade. MainWindow only interacts with this class.
## Owns ConnectorManager (left of contract) and ProcessingManager (right of contract).
## @ingroup managers
class ModuleManager(QObject):

    connectionStatus = Signal(str, bool)          ##< Forwarded from ConnectorManager.
    filterOutput     = Signal(str, float, float)  ##< Forwarded from ProcessingManager.

    ## @brief Wire connectors, processing and widgets together; load persisted connector settings last.
    ## @note Call order matters: _wire() must run before load_settings(), since load_settings() may
    ## trigger an immediate connector.connect() that starts emitting dataReady.
    def __init__(self, parent=None):
        super().__init__(parent)
        self._registry   = ModuleRegistry(parent=self)
        self._registry.check_first_run()
        self._connectors = ConnectorManager(parent=self)
        self._processing = ProcessingManager(parent=self)
        self._ui         = UiElementManager(parent=self)
        self._wiring     = Wiring(self._connectors, self._processing, self._ui)
        self._wire()
        self._connectors.load_settings()

    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        self._connectors.connectionStatus.connect(self.connectionStatus)
        self._processing.filterOutput.connect(self.filterOutput)
        for key, w in self._ui.get_elements().items():
            if hasattr(w, 'tagChanged'):
                w.tagChanged.connect(lambda field, k=key: self._on_tag_changed(k, field))
        self._wiring.resolve()

    ## @brief Re-wire after a subscription change triggered by an InputTemplate config menu.
    def _on_tag_changed(self, ui_key: str, new_field: str):
        self._ui.update_subscription(ui_key, new_field)
        self._wiring.reset()
        self._wiring.resolve()

    def connect(self):
        self._connectors.connect()

    def disconnect(self):
        self._connectors.disconnect()

    def send(self, tag: str, value: float):
        self._connectors.send(tag, value)

    ## @brief Open the configuration dialog for all active connectors.
    def open_connector_config(self, parent=None):
        self._connectors.open_config_dialog(parent)

    def get_plot_widgets(self) -> list:
        return self._ui.get_plot_widgets()

    def get_input_widgets(self) -> list:
        return self._ui.get_input_widgets()

    ## @brief Return a single "PPC" top-level menu containing all module submenus.
    ## Language stays a separate top-level entry in MainWindow — it is not a PPC domain concern.
    def collect_menus(self) -> list:
        ppc = QMenu("PPC")
        for m in self._connectors.collect_menus():
            ppc.addMenu(m)
        for m in self._processing.collect_menus():
            ppc.addMenu(m)
        ui_menus = self._ui.collect_menus()
        if ui_menus:
            controls = QMenu("Controls")
            for m in ui_menus:
                controls.addMenu(m)
            ppc.addMenu(controls)
        ppc.addSeparator()
        ppc.addMenu(self._registry.get_menu())
        return [ppc]

    ## @brief Add each connector's status widget to the given QStatusBar.
    def contribute_to_statusbar(self, statusbar) -> None:
        self._connectors.contribute_to_statusbar(statusbar)

    ## @brief Teardown hook for runtime module unloading.
    ## @note Currently unused — module selection (ModuleRegistry) requires an app restart to
    ## take effect, so nothing ever unloads at runtime yet. Kept intentionally: once
    ## ModuleRegistry's static restart-required model is replaced by a Factory-driven one
    ## (see @ref managers — MenuFactory direction), live unload becomes real and needs this hook.
    def unload(self):
        pass
