# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Facade over ConnectorManager and ProcessingManager.

## @defgroup managers Managers
## @brief How the Manager layer is built: one Manager per group (Connectors, Processing),
## plus ModuleManager as the outer Facade that MainWindow talks to.
##
## ConnectorManager and ProcessingManager each own the active instances of their group
## (instantiated via ModuleLoader from QSettings/Entry Points) and expose a uniform surface
## (collect_menus(), contribute_to_statusbar()) regardless of which concrete modules are active.
## ModuleManager composes both and additionally builds the UI widgets directly in
## _build_plot_widgets()/_build_input_widgets() — there is no UiElementManager (see @ref ui).
##
## @warning T082 (partially resolved): Filter→Plot is no longer broadcast — ModuleManager._wire()
## connects each Filter directly to the widgets that declared its field via
## ProcessingManager.get_field_producers() + PlotTemplate.get_fields(). Still open: Connector
## intake has no explicit narrowing yet, and the send path (Input→Connector) has no gating —
## ConnectorManager.send() still fans out to every active connector. Tracked in docs/todo.md.
##
## @todo ModuleRegistry's module selection still requires an app restart to take effect
## ("Restart required to apply changes"). Planned direction: replace the static Registry with
## a Factory that can swap modules live — ModuleManager.unload() is the teardown hook reserved
## for that, currently unused.

from PySide6.QtCore import QObject, Signal

from ppc.managers.connector_manager import ConnectorManager
from ppc.managers.processing_manager import ProcessingManager
from ppc.managers.module_registry import ModuleRegistry
from ppc.ui.widgets.plot import PlotTemplate
from ppc.ui.widgets.input import InputTemplate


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
        self._registry = ModuleRegistry(parent=self)
        self._registry.check_first_run()
        self._connectors  = ConnectorManager(parent=self)
        self._processing  = ProcessingManager(parent=self)
        self._plot_widgets  = self._build_plot_widgets()
        self._input_widgets = self._build_input_widgets()
        self._wire()
        self._connectors.load_settings()

    ## @todo Field name and value range ("t_act", "t_set", 0.0-130.0) are hardcoded here; should be
    ## derived from connector-declared fields and QSettings instead.
    def _build_plot_widgets(self) -> list:
        return [PlotTemplate(["t_act"])]

    def _build_input_widgets(self) -> list:
        w = InputTemplate()
        w.setName("Temperature")
        w.setBoundaries(0.0, 130.0)
        w.setTag("t_set")
        return [w]

    ## @todo Connector intake and the send path (Input→Connector) are still static/broadcast.
    ## Plot wiring (T082) is resolved: each Filter connects directly to the widgets that
    ## declared its field, via get_field()/get_fields() — no broadcast, no runtime field-check.
    def _wire(self):
        self._connectors.dataReady.connect(self._processing.process)
        self._connectors.connectionStatus.connect(self.connectionStatus)
        self._processing.filterOutput.connect(self.filterOutput)
        for producer in self._processing.get_field_producers():
            for w in self._plot_widgets:
                if producer.get_field() in w.get_fields():
                    producer.filterOutput.connect(w.replot)
        for w in self._input_widgets:
            w.valueOutput.connect(self.send)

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
        return self._plot_widgets

    def get_input_widgets(self) -> list:
        return self._input_widgets

    ## @brief Collect QMenu contributions from all active modules.
    def collect_menus(self) -> list:
        menus = [self._registry.get_menu()]
        menus += self._connectors.collect_menus() + self._processing.collect_menus()
        for w in self._plot_widgets:
            if hasattr(w, 'get_menu') and (m := w.get_menu()) is not None:
                menus.append(m)
        return menus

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
