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
## that tag.
##
## No module selection in ModuleRegistry's "Modules" menu requires an app restart anymore.
## All three domains take effect live: ModuleRegistry's processorAdded/processorRemoved,
## uiElementAdded/uiElementRemoved and connectorToggled drive ModuleManager's
## _on_processor_added()/_on_processor_removed(), _on_ui_element_added()/
## _on_ui_element_removed() and _on_connector_toggled(), which instantiate/tear down through
## each domain Manager's add_instance()/remove_instance() and re-resolve Wiring (Connectors are
## the exception — see _on_connector_toggled()'s note on why no Wiring re-resolve is needed
## there).

from PySide6.QtCore import QObject, Signal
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

    plotWidgetAdded  = Signal(object)  ##< A live-added UI element with output_type None —
    ## MainWindow adds it to its plot layout.

    inputWidgetAdded = Signal(object)  ##< A live-added UI element with output_type SetPoint —
    ## MainWindow adds it to its input layout.

    uiWidgetRemoved  = Signal(object)  ##< A live-removed UI element, either kind —
    ## MainWindow detaches it from whichever layout it was in and schedules deleteLater().

    connectorStatusWidgetAdded   = Signal(object)  ##< A live-added Connector's status QLabel —
    ## MainWindow adds it to the status bar as a permanent widget.

    connectorStatusWidgetRemoved = Signal(object)  ##< A live-removed Connector's status QLabel —
    ## MainWindow removes it from the status bar and schedules deleteLater().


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
        self._ui.load_settings()

        self._wiring     = Wiring(self._connectors, self._processing, self._ui)

        self._registry.set_field_source(self._wiring.get_available_connector_fields)

        self._wire()

        self._connectors.load_settings()

        self._registry.processorAdded.connect(self._on_processor_added)
        self._registry.processorRemoved.connect(self._on_processor_removed)
        self._registry.uiElementAdded.connect(self._on_ui_element_added)
        self._registry.uiElementRemoved.connect(self._on_ui_element_removed)
        self._registry.connectorToggled.connect(self._on_connector_toggled)




    # ── Startup wiring ────────────────────────────────────────────────────────

    ## @brief Startup wiring: connector data into the processors, each UI element's and
    ## processor's own signals, then the cross-domain connections via Wiring.
    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        for key, w in self._ui.get_elements().items():
            self._wire_ui_element(key, w)
        for p in self._processing.get_processors():
            self._wire_processor(p)
        self._wiring.resolve()


    ## @brief Connect one UI element's subscriptionChanged/configChanged/set_wiring — shared by
    ## the startup loop in _wire() and _on_ui_element_added()'s live-add path.
    def _wire_ui_element(self, key: str, w):
        subscription_changed = getattr(w, 'subscriptionChanged', None)
        if subscription_changed is not None:
            subscription_changed.connect(lambda fields, k=key: self._on_subscription_changed(k, fields))
        config_changed = getattr(w, 'configChanged', None)
        if config_changed is not None:
            config_changed.connect(self._on_ui_element_config_changed)
        set_wiring = getattr(w, 'set_wiring', None)
        if set_wiring is not None:
            set_wiring(self._wiring)


    ## @brief Connect one Processor's configChanged/set_wiring — shared by the startup loop in
    ## _wire() and _on_processor_added()'s live-add path, so both go through one place.
    def _wire_processor(self, p):
        config_changed = getattr(p, 'configChanged', None)
        if config_changed is not None:
            config_changed.connect(self._on_processor_config_changed)
        set_wiring = getattr(p, 'set_wiring', None)
        if set_wiring is not None:
            set_wiring(self._wiring)




    # ── Live processors ───────────────────────────────────────────────────────

    ## @brief Live counterpart to ModuleRegistry's "Add <Processor>..." — instantiate
    ## immediately, wire it in, and fold it into the active Wiring graph. No-op if type_ isn't
    ## a registered Entry Point (ProcessingManager.add_instance() already logged why).
    def _on_processor_added(self, key: str, type_: str):
        p = self._processing.add_instance(key, type_)
        if p is None:
            return
        self._wire_processor(p)
        self._wiring.reset()
        self._wiring.resolve()


    ## @brief Live counterpart to removing a Processor instance via the Modules menu.
    ## Disconnects configChanged explicitly rather than relying on GC — the instance may still
    ## be briefly referenced elsewhere (e.g. a pending Qt event) after this call returns.
    def _on_processor_removed(self, key: str):
        p = self._processing.remove_instance(key)
        if p is None:
            return
        config_changed = getattr(p, 'configChanged', None)
        if config_changed is not None:
            try:
                config_changed.disconnect(self._on_processor_config_changed)
            except RuntimeError:
                pass
        self._wiring.reset()
        self._wiring.resolve()




    # ── Live UI elements ──────────────────────────────────────────────────────

    ## @brief Live counterpart to ModuleRegistry's "Add <UI Element>..." — instantiate
    ## immediately, wire it in, fold it into the active Wiring graph, and tell MainWindow which
    ## layout to add it to. No-op if type_ isn't a registered Entry Point (UiElementManager.
    ## add_instance() has nothing to log — unlike ProcessingManager, since ModuleRegistry
    ## already validated type_ against the same ModuleLoader.available() the dialog offered
    ## choices from; only kept here for symmetry with _on_processor_added()'s guard).
    def _on_ui_element_added(self, key: str, type_: str):
        w = self._ui.add_instance(key, type_)
        if w is None:
            return
        self._wire_ui_element(key, w)
        self._wiring.reset()
        self._wiring.resolve()
        if w.output_type is None:
            self.plotWidgetAdded.emit(w)
        else:
            self.inputWidgetAdded.emit(w)


    ## @brief Live counterpart to removing a UI Element instance via the Modules menu.
    ## Disconnects subscriptionChanged/configChanged explicitly rather than relying on GC, same
    ## reasoning as _on_processor_removed(). Uses disconnect() with no target — these are
    ## per-instance bound signals (not shared across elements), so dropping every slot on this
    ## one instance's signal is safe and avoids needing to reconstruct the exact lambda
    ## identity _wire_ui_element() connected.
    def _on_ui_element_removed(self, key: str):
        w = self._ui.remove_instance(key)
        if w is None:
            return
        for signal_name in ('subscriptionChanged', 'configChanged'):
            signal = getattr(w, signal_name, None)
            if signal is not None:
                try:
                    signal.disconnect()
                except RuntimeError:
                    pass
        self._wiring.reset()
        self._wiring.resolve()
        self.uiWidgetRemoved.emit(w)




    # ── Live connectors ───────────────────────────────────────────────────────

    ## @brief Live counterpart to checking/unchecking a Connector type in the Modules menu.
    ## @note No Wiring.reset()/resolve() here, unlike the other two domains — Wiring never
    ## connects to an individual Connector. It wires UI input widgets to the *aggregate*
    ## ConnectorManager.send() (which re-dispatches to whichever connectors currently
    ## accepts_tag() a given tag, queried fresh on every send() call) and ConnectorManager
    ## re-emits every member connector's dataReady/statusChanged through its own aggregate
    ## signals — both already wired once in _wire()/ModuleManager.__init__ and unaffected by
    ## which concrete connectors are currently in ConnectorManager._connectors.
    def _on_connector_toggled(self, type_: str, active: bool):
        if active:
            c = self._connectors.add_instance(type_)
            if c is None:
                return
            w = c.get_status_widget()
            if w is not None:
                self.connectorStatusWidgetAdded.emit(w)
        else:
            c = self._connectors.remove_instance(type_)
            if c is None:
                return
            w = c.get_status_widget()
            if w is not None:
                self.connectorStatusWidgetRemoved.emit(w)




    # ── Re-wiring on changes ──────────────────────────────────────────────────

    ## @brief Re-wire after a subscription change (QtPlotTemplate's/QtDisplayBoard's
    ## "Subscribe to...", QtInputTemplate's "Set Feedback Tag...").
    def _on_subscription_changed(self, ui_key: str, fields: list[str]):
        self._ui.set_subscriptions(ui_key, fields)
        self._resolve_after_subscription_change()

    ## @brief Persist the subscription table and re-resolve Wiring from it.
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


    ## @brief Save every UI element's settings after one's rename/range/label (or similar
    ## non-wiring-relevant) change. No Wiring reset/resolve needed here, unlike
    ## _on_processor_config_changed() — a name or Y-range change doesn't affect which fields
    ## connect to which element, only the subscription table (handled separately) does.
    def _on_ui_element_config_changed(self):
        self._ui.save_settings()




    # ── Connector control ─────────────────────────────────────────────────────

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




    # ── Layout ────────────────────────────────────────────────────────────────

    ## @brief Return active plot widgets, for MainWindow's layout.
    def get_plot_widgets(self) -> list:
        return self._ui.get_plot_widgets()

    ## @brief Return active input widgets, for MainWindow's layout.
    def get_input_widgets(self) -> list:
        return self._ui.get_input_widgets()




    # ── Menus and status bar ──────────────────────────────────────────────────

    ## @brief Return a single "PPC" top-level menu containing all module submenus.
    ## Language stays a separate top-level entry in MainWindow — it is not a PPC domain concern.
    ## @note All three domain Managers each own a persistent submenu ("Connection"/
    ## "Processing"/"UI Widget") that hides itself via menuAction().setVisible() when empty —
    ## no conditional wrapping/omission here.
    ## @note "Modules" comes first — adding/removing modules is the entry point to everything
    ## the domain submenus below it then configure.
    def collect_menus(self) -> list:
        ppc = QMenu("PPC")
        ppc.addMenu(self._registry.get_menu())
        ppc.addSeparator()
        for m in self._connectors.collect_menus():
            ppc.addMenu(m)
        for m in self._processing.collect_menus():
            ppc.addMenu(m)
        for m in self._ui.collect_menus():
            ppc.addMenu(m)
        return [ppc]


    ## @brief Re-apply translated menu titles and rebuild translated entries in every module
    ## menu — called by MainWindow on a runtime language change.
    def retranslate_menus(self) -> None:
        self._registry.retranslate_menu()
        self._connectors.retranslate_menu()
        self._processing.retranslate_menu()
        self._ui.retranslate_menu()


    ## @brief Add each connector's status widget to the given QStatusBar.
    def contribute_to_statusbar(self, statusbar) -> None:
        self._connectors.contribute_to_statusbar(statusbar)
