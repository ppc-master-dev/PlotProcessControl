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
## stay in ModuleManager._wire(). The send path (Input→Connector) fans out through
## ConnectorManager.send(), which dispatches only to connectors whose accepts_tag() accepts
## that tag (T092/T095).
##
## @todo ModuleRegistry's module selection still requires an app restart to take effect
## ("Restart required to apply changes"). Planned direction: replace the static Registry with
## a Factory that can swap modules live — ModuleManager.unload() is the teardown hook reserved
## for that, currently unused.

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMenu

from ppc.platform.app_identity import app_settings
from ppc.managers.connector_manager import ConnectorManager
from ppc.managers.processing_manager import ProcessingManager
from ppc.managers.ui_element_manager import UiElementManager
from ppc.managers.module_registry import ModuleRegistry
from ppc.managers.wiring import Wiring


## @brief Outer facade. MainWindow only interacts with this class.
## Owns ConnectorManager (left of contract) and ProcessingManager (right of contract).
## @ingroup managers
class ModuleManager(QObject):


    ## @brief Wire connectors, processing and widgets together; load persisted settings last.
    ## @note Call order matters: processing.load_settings() must run before _wire() (which calls
    ## Wiring.resolve()) — a QtDataFilter's persisted field override must already be in effect
    ## before resolve() connects by whatever get_field() currently returns, or the very first
    ## connection would be built against the wrong field. Connector settings load after _wire()
    ## instead, since load_settings() there may trigger an immediate connector.open() that starts
    ## emitting dataReady — the opposite ordering constraint, for the opposite reason.
    def __init__(self, parent=None):
        super().__init__(parent)
        self._registry   = ModuleRegistry(parent=self)
        self._registry.check_first_run()
        self._connectors = ConnectorManager(parent=self)
        self._processing = ProcessingManager(parent=self)
        self._processing.load_settings()
        self._ui         = UiElementManager(parent=self)
        self._wiring     = Wiring(self._connectors, self._processing, self._ui)
        self._wire()
        self._connectors.load_settings()

    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        for key, w in self._ui.get_elements().items():
            tag_changed = getattr(w, 'tagChanged', None)
            if tag_changed is not None:
                tag_changed.connect(lambda field, k=key: self._on_tag_changed(k, field))
            subscription_changed = getattr(w, 'subscriptionChanged', None)
            if subscription_changed is not None:
                subscription_changed.connect(lambda fields, k=key: self._on_subscription_changed(k, fields))
            set_wiring = getattr(w, 'set_wiring', None)
            if set_wiring is not None:
                set_wiring(self._wiring)
        for p in self._processing.get_processors():
            config_changed = getattr(p, 'configChanged', None)
            if config_changed is not None:
                config_changed.connect(self._on_processor_config_changed)
            set_wiring = getattr(p, 'set_wiring', None)
            if set_wiring is not None:
                set_wiring(self._wiring)
        self._wiring.resolve()

    ## @brief Re-wire after a single-field subscription change (QtInputTemplate's "Set Field...").
    def _on_tag_changed(self, ui_key: str, new_field: str):
        self._ui.set_subscription(ui_key, new_field)
        self._resolve_after_subscription_change()

    ## @brief Re-wire after a multi-field subscription change (e.g. QtDisplayBoard's
    ## "Subscribe to...").
    def _on_subscription_changed(self, ui_key: str, fields: list[str]):
        self._ui.set_subscriptions(ui_key, fields)
        self._resolve_after_subscription_change()

    def _resolve_after_subscription_change(self):
        self._ui.save_subscriptions(app_settings())
        self._wiring.reset()
        self._wiring.resolve()

    ## @brief Re-wire after a Processor's field/bounds change (e.g. QtDataFilter's
    ## "Set Field.../Set Range..."). Saves every processor's settings, not just the one that
    ## changed — same "just persist everything" approach _resolve_after_subscription_change()
    ## already takes for UI subscriptions.
    def _on_processor_config_changed(self):
        self._processing.save_settings()
        self._wiring.reset()
        self._wiring.resolve()

    ## @brief Open every active connector.
    def open(self):
        self._connectors.open()

    ## @brief Close every active connector.
    def close(self):
        self._connectors.close()

    ## @brief Forward a tag/value pair to ConnectorManager.send().
    def send(self, tag: str, value: float):
        self._connectors.send(tag, value)

    ## @brief Open the configuration dialog for all active connectors.
    def open_connector_config(self, parent=None):
        self._connectors.open_config_dialog(parent)

    ## @brief Return active plot widgets, for MainWindow's layout.
    def get_plot_widgets(self) -> list:
        return self._ui.get_plot_widgets()

    ## @brief Return active input widgets, for MainWindow's layout.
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
    ## (a "MenuFactory" — instantiates/tears down modules live and places their menus by role,
    ## e.g. Connection vs. Processing vs. Modules), live unload becomes real and needs this hook.
    def unload(self):
        pass
