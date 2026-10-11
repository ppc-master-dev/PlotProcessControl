# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all Connectors left of the internal dict contract.

from PySide6.QtCore import QObject, Signal
from ppc.platform.app_identity import app_settings, settings_list
from ppc.managers.module_loader import ModuleLoader
from ppc.config import CONNECTOR_DEFAULTS, CONNECTOR_CONFIG
from PySide6.QtWidgets import QMenu


## @brief Owns and manages all active Connectors.
## Aggregates dataReady and connectionStatus from each Connector and re-emits them.
## @ingroup managers
class ConnectorManager(QObject):

    dataReady        = Signal(dict)       ##< Aggregated from all connectors.
    connectionStatus = Signal(str, bool)  ##< Forwarded from each connector: (name, connected)

    ## @brief Instantiate the active connectors from QSettings (modules/connectors).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    def __init__(self, parent=None):
        super().__init__(parent)

        s = app_settings()
        active = settings_list(s, "modules/connectors", CONNECTOR_DEFAULTS)

        self._connectors = ModuleLoader.instantiate('ppc.connectors', active, CONNECTOR_CONFIG)

        for c in self._connectors:
            c.dataReady.connect(self.dataReady)
            c.statusChanged.connect(self.connectionStatus)

        self._menu = QMenu(self.tr("Connection"))  ##< Persistent, mirrors ProcessingManager's
        ## "Processing" / UiElementManager's "UI Widget" — kept alive across
        ## add_instance()/remove_instance() so ModuleManager only ever adds one "Connection"
        ## QAction to "PPC". Left unpopulated here rather than refreshed eagerly — same
        ## reasoning as the other two Managers: collect_menus() does the first refresh.
        self._menu.setObjectName("ppc_connection")




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Load each connector's own persisted settings and auto-connect where declared.
    ## @note Side effect: a connector may open a connection from should_auto_connect(), i.e. calling
    ## load_settings() can implicitly open a network connection.
    def load_settings(self):
        s = app_settings()

        for c in self._connectors:
            c.load_settings(s)
            if c.should_auto_connect(s):
                c.open()




    # ── Live instances ────────────────────────────────────────────────────────

    ## @brief Instantiate and register one new Connector by type at runtime — the live
    ## counterpart to the flat type list __init__ bootstraps from. Connectors are
    ## single-instance-per-type (no user-chosen instance key like Processors/UI Elements — see
    ## ModuleRegistry's "Connectors stay one-checkbox-per-type" note), so type_ doubles as the
    ## instance identity, matching ModuleLoader.instantiate()'s own `_module_key = key` tagging.
    ## @return The new instance, or None if type_ isn't a registered Entry Point.
    def add_instance(self, type_: str):
        new = ModuleLoader.instantiate('ppc.connectors', [type_], CONNECTOR_CONFIG)
        if not new:
            return None
        c = new[0]
        c.dataReady.connect(self.dataReady)
        c.statusChanged.connect(self.connectionStatus)
        self._connectors.append(c)
        s = app_settings()
        c.load_settings(s)
        if c.should_auto_connect(s):
            c.open()
        self._refresh_menu()
        return c


    ## @brief Close and remove one Connector by type — the live counterpart to
    ## unchecking it in the Modules menu. Its QSettings group is left untouched (unlike
    ## Processor/UI instance removal) — re-enabling the same type later should remember its
    ## prior configuration, the same way toggling it off and back on always has.
    ## @return The removed instance, or None if no active connector has that type.
    def remove_instance(self, type_: str):
        for i, c in enumerate(self._connectors):
            if getattr(c, '_module_key', None) == type_:
                c.close()
                c.dataReady.disconnect(self.dataReady)
                c.statusChanged.disconnect(self.connectionStatus)
                removed = self._connectors.pop(i)
                self._refresh_menu()
                return removed
        return None




    # ── Connector control ─────────────────────────────────────────────────────

    ## @brief Open every active connector.
    def open(self):
        for c in self._connectors:
            c.open()

    ## @brief Close every active connector.
    def close(self):
        for c in self._connectors:
            c.close()

    ## @brief Dispatch a tag/value pair to the connector(s) that declared interest in that tag.
    def send(self, tag: str, value: float):
        for c in self._connectors:
            if c.accepts_tag(tag):
                c.send(tag, value)

    ## @brief Open every active connector's configuration dialog.
    def open_config_dialog(self, parent=None):
        for c in self._connectors:
            c.open_config_dialog(parent)




    # ── Menu and status bar ───────────────────────────────────────────────────

    ## @brief Return the persistent "Connection" QMenu — always the same object, so
    ## ModuleManager only ever adds it to "PPC" once — its content can change live after
    ## startup, unlike before. Mirrors ProcessingManager/UiElementManager.
    def collect_menus(self) -> list:
        self._refresh_menu()
        return [self._menu]


    ## @brief Re-apply the translated menu title and rebuild the content, whose entries are
    ## created translated on every build — called on a runtime language change.
    def retranslate_menu(self):
        self._menu.setTitle(self.tr("Connection"))
        self._refresh_menu()


    ## @brief Rebuild the "Connection" menu's content from the current connector list. Called
    ## at first collect_menus() and again on every add_instance()/remove_instance() —
    ## eager, not lazy-on-open, since the menu is hidden via menuAction().setVisible() when
    ## empty and a hidden QMenu can never fire its own aboutToShow.
    def _refresh_menu(self):
        self._menu.clear()
        for c in self._connectors:
            m = c.get_menu()
            if m is not None:
                self._menu.addMenu(m)
        self._menu.menuAction().setVisible(not self._menu.isEmpty())


    ## @brief Add each connector's status QLabel as a permanent widget on the given statusbar.
    def contribute_to_statusbar(self, statusbar) -> None:
        for c in self._connectors:
            w = c.get_status_widget()
            if w is not None:
                statusbar.addPermanentWidget(w)
