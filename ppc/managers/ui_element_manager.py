# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all UI widgets discovered via Entry Points.

from PySide6.QtCore import QObject, QSettings
from PySide6.QtWidgets import QMenu
from ppc.platform.app_identity import app_settings, settings_list, read_instances, write_instances
from ppc.managers.module_loader import ModuleLoader
from ppc.config import UI_DEFAULTS, UI_CONFIG
from ppc.contracts import SetPoint
from ppc.ui.abc.ui_element import UiElement


## @brief Owns and manages all active UI widgets (plots and inputs).
## Mirrors the ConnectorManager/ProcessingManager pattern — widgets are discovered via
## Entry Points ("ppc.ui_elements") and configured from QSettings and _UI_CONFIG.
## Splits elements into plot widgets (output_type is None) and input widgets
## (output_type is SetPoint) using the contract declarations from @ref contracts.
## Exposes get_subscriptions() for Wiring — the configurable table of which element
## subscribes to which filter field(s). One element can subscribe to several fields
## (e.g. a QtPlotTemplate showing two curves) — each key maps to a list, never a bare str.
## @ingroup managers
class UiElementManager(QObject):

    ## @brief Instantiate the active UI elements from QSettings ("ui_elements/instances").
    ## @note Several instances can share one type (e.g. two QtPlotTemplate instances
    ## showing different fields) — the persisted form is a list of {key, type} pairs, not a
    ## flat list of type keys (same as for Processors). Falls back to one default
    ## instance per UI_DEFAULTS type (key == type) if nothing is persisted yet, migrating the
    ## older flat "modules/ui_elements" list if present — not auto-migrated beyond that.
    ## @note Constructs via ModuleLoader.instantiate_instances() — same mechanism
    ## ProcessingManager already uses, tags each instance with _module_key/_module_type for
    ## free instead of assigning them by hand. "subscribe" is stripped from each type's config
    ## first — it isn't a constructor kwarg, and instantiate_instances() applies the same
    ## kwargs to every instance of a type, so it has to come out before construction rather
    ## than being popped per-instance the way the old manual loop did.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = app_settings()
        instances = read_instances(s, "ui_elements/instances")
        if not instances:
            active = settings_list(s, "modules/ui_elements", UI_DEFAULTS)
            instances = [{"key": t, "type": t} for t in active]
            write_instances(s, "ui_elements/instances", instances)

        type_config = {t: {k: v for k, v in cfg.items() if k != 'subscribe'}
                       for t, cfg in UI_CONFIG.items()}
        elements = ModuleLoader.instantiate_instances('ppc.ui_elements', instances, type_config)

        self._elements: dict[str, UiElement] = {}
        self._subscriptions: dict[str, list[str]] = {}

        for e in elements:
            key = e._module_key
            self._elements[key] = e
            self._apply_subscription_default(key, self._default_subscribe(e, e._module_type), s)

        self._menu = QMenu(self.tr("UI Widget"))  ##< Persistent, mirrors ProcessingManager's "Processing"
        ## menu — kept alive across add_instance()/remove_instance() so ModuleManager
        ## only ever adds one "UI Widget" QAction to "PPC". Left unpopulated here rather than
        ## refreshed eagerly — collect_menus() does the first refresh, same reasoning as
        ## ProcessingManager: every element mock in the test suite's shared fixtures would
        ## otherwise need get_menu() stubbed just to survive __init__.




    # ── Subscription defaults ─────────────────────────────────────────────────

    ## @brief The subscription an element starts with: UI_CONFIG's "subscribe" if declared, else
    ## [element.get_field()] — QtInputTemplate's feedback tag already *is* its subscription, a
    ## second copy in UI_CONFIG would only drift. Without this fallback an Input stayed unwired
    ## until its tag was changed away and back.
    @staticmethod
    def _default_subscribe(element, type_: str) -> list[str] | None:
        declared = UI_CONFIG.get(type_, {}).get('subscribe')
        if declared is not None:
            return declared
        get_field = getattr(element, 'get_field', None)
        field = get_field() if callable(get_field) else None
        return [field] if isinstance(field, str) and field else None


    ## @brief Apply a subscription default for one instance key, then let a persisted override
    ## win if one exists.
    ## @note Fixes a real gap: checking s.contains() directly, independent of whether a static
    ## UI_CONFIG "subscribe" default exists, means every element key gets a chance to reload a
    ## persisted override — not just the ones UI_CONFIG happens to pre-declare a default for.
    ## QtInputTemplate has no static default, so before this a persisted subscription set via a
    ## live feedback tag change was silently never reloaded on the next start, even though it
    ## was correctly written.
    def _apply_subscription_default(self, key: str, default_subscribe, s: QSettings) -> None:
        settings_key = f"ui/subscriptions/{key}"
        if s.contains(settings_key):
            self._subscriptions[key] = settings_list(s, settings_key, list(default_subscribe or []))
        elif default_subscribe is not None:
            self._subscriptions[key] = list(default_subscribe)




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Read every active element's own settings from its own QSettings group and apply
    ## them. Not called from __init__ — ModuleManager calls this explicitly, mirroring
    ## ProcessingManager's load_settings() (external call, not self-invoked at construction).
    def load_settings(self) -> None:
        s = app_settings()
        for e in self._elements.values():
            e.load_settings(s)


    ## @brief Write every active element's current settings to its own QSettings group.
    ## Called on any single element's configChanged, same "just save everything" approach
    ## ProcessingManager.save_settings() already takes for Processors.
    def save_settings(self) -> None:
        s = app_settings()
        for e in self._elements.values():
            e.save_settings(s)




    # ── Queries ───────────────────────────────────────────────────────────────

    ## @brief Return widgets that only consume data (output_type is None).
    def get_plot_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is None]

    ## @brief Return widgets that also produce output (output_type is SetPoint).
    def get_input_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is SetPoint]

    ## @brief Return all elements by key for selective lookup in Wiring.
    def get_elements(self) -> dict[str, UiElement]:
        return self._elements




    # ── Subscriptions ─────────────────────────────────────────────────────────

    ## @brief Return the connection table: {ui_key: [field_name, ...]}.
    ## Used by Wiring to connect each element to its declared filter source(s).
    def get_subscriptions(self) -> dict[str, list[str]]:
        return self._subscriptions


    ## @brief Replace a single entry's field list (runtime only, not persisted). Mirrors
    ## Connector's set_settings()/save_settings() split — call save_subscriptions() separately
    ## to persist, then Wiring.reset() + resolve() to apply the change.
    def set_subscriptions(self, key: str, fields: list[str]):
        self._subscriptions[key] = list(fields)


    ## @brief Write the current connection table to QSettings.
    def save_subscriptions(self, s: QSettings) -> None:
        for key, fields in self._subscriptions.items():
            s.setValue(f"ui/subscriptions/{key}", fields)




    # ── Live instances ────────────────────────────────────────────────────────

    ## @brief Instantiate and register one new UI element instance at runtime — the live
    ## counterpart to the instance list __init__ bootstraps from.
    ## @note load_settings() runs right after construction, same ordering ProcessingManager's
    ## add_instance() uses — a bootstrap dialog that already wrote settings straight to this
    ## key's QSettings group (before this call) would otherwise only see the type's generic
    ## UI_CONFIG defaults. Subscription default applied the same way __init__ does — via
    ## _apply_subscription_default(), which also picks up a persisted override left over from
    ## the same key being used, removed, and re-added (save_subscriptions() never retroactively
    ## clears a stale entry, matching ModuleRegistry._remove_instance()'s own QSettings cleanup
    ## for the type's OTHER settings, just not this one, which UiElementManager alone owns).
    ## @return The new instance, or None if type_ isn't a registered Entry Point.
    def add_instance(self, key: str, type_: str):
        cfg = dict(UI_CONFIG.get(type_, {}))
        cfg.pop('subscribe', None)
        new = ModuleLoader.instantiate_instances(
            'ppc.ui_elements', [{"key": key, "type": type_}], {type_: cfg})
        if not new:
            return None
        element = new[0]
        s = app_settings()
        self._apply_subscription_default(key, self._default_subscribe(element, type_), s)
        self._elements[key] = element
        element.load_settings(s)
        self._refresh_menu()
        return element


    ## @brief Remove and return one UI element instance by its key — the live
    ## counterpart to dropping it from "ui_elements/instances".
    ## @return The removed instance, or None if no active instance has that key.
    def remove_instance(self, key: str):
        element = self._elements.pop(key, None)
        if element is None:
            return None
        self._subscriptions.pop(key, None)
        self._refresh_menu()
        return element




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return the persistent "UI Widget" QMenu — always the same object, so ModuleManager
    ## only ever adds it to "PPC" once — its content can change live after startup.
    def collect_menus(self) -> list:
        self._refresh_menu()
        return [self._menu]

    ## @brief Re-apply the translated menu title and rebuild the content, whose entries are
    ## created translated on every build — called on a runtime language change.
    def retranslate_menu(self):
        self._menu.setTitle(self.tr("UI Widget"))
        self._refresh_menu()


    ## @brief Rebuild the "UI Widget" menu's content from the current element list. Called at
    ## first collect_menus() and again on every add_instance()/remove_instance() —
    ## eager, not lazy-on-open, since the menu is hidden via menuAction().setVisible() when
    ## empty and a hidden QMenu can never fire its own aboutToShow. Mirrors
    ## ProcessingManager._refresh_menu().
    def _refresh_menu(self):
        self._menu.clear()
        for e in self._elements.values():
            if (m := e.get_menu()) is not None:
                self._menu.addMenu(m)
        self._menu.menuAction().setVisible(not self._menu.isEmpty())
