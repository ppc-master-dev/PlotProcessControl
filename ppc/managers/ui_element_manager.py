# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all UI widgets discovered via Entry Points.

from typing import Protocol, cast
from PySide6.QtCore import QObject, QSettings
from PySide6.QtWidgets import QMenu
from ppc.platform.app_identity import app_settings, settings_list, read_instances, write_instances
from ppc.managers.module_loader import ModuleLoader
from ppc.config import UI_DEFAULTS, UI_CONFIG
from ppc.contracts import SetPoint


## @brief Structural shape Wiring needs from a field-consuming UI element — the single
## receiver slot both QtPlotTemplate and QtInputTemplate expose.
## @note Protocol, not a shared base class: QtInputTemplate(QWidget) and QtPlotTemplate
## (pg.PlotWidget) have different Qt base classes — a real ABC risks the Shiboken/metaclass
## conflict already worked around differently for Connector/Processor (see T086). Mirrors
## FieldProducer's placement precedent in processing_manager.py.
class FieldConsumer(Protocol):
    ## @brief Receive one field's latest sample.
    ## @param field     Field name.
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value.
    def on_field_sample(self, field: str, timestamp: float, value: float) -> None: ...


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
    ## @note T123: several instances can share one type (e.g. two QtPlotTemplate instances
    ## showing different fields) — the persisted form is a list of {key, type} pairs, not a
    ## flat list of type keys (mirrors T089's Processor treatment). Falls back to one default
    ## instance per UI_DEFAULTS type (key == type) if nothing is persisted yet, migrating the
    ## pre-T123 flat "modules/ui_elements" list if present — not auto-migrated beyond that;
    ## per-instance state from before T123 didn't exist to lose (UI elements have no
    ## load_settings()/save_settings() hooks, only the subscription table, itself already
    ## keyed by what becomes the instance key here).
    ## @note "subscribe" is stripped from each element's type config before passing the
    ## remaining kwargs to the constructor — it isn't a constructor kwarg.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = app_settings()
        instances = read_instances(s, "ui_elements/instances")
        if not instances:
            active = settings_list(s, "modules/ui_elements", UI_DEFAULTS)
            instances = [{"key": t, "type": t} for t in active]
            write_instances(s, "ui_elements/instances", instances)

        available = ModuleLoader.available('ppc.ui_elements')
        self._elements: dict[str, object] = {}
        self._subscriptions: dict[str, list[str]] = {}

        for inst in instances:
            key, type_ = inst["key"], inst["type"]
            if type_ not in available:
                continue
            cfg = dict(UI_CONFIG.get(type_, {}))
            if 'subscribe' in cfg:
                self._subscriptions[key] = list(cfg.pop('subscribe'))
            self._elements[key] = available[type_](**cfg)

        for key in list(self._subscriptions.keys()):
            self._subscriptions[key] = settings_list(
                s, f"ui/subscriptions/{key}", self._subscriptions[key])

        self._menu = QMenu("UI Widget")  ##< Persistent, mirrors ProcessingManager's "Processing"
        ## menu — kept alive across add_instance()/remove_instance() so ModuleManager
        ## only ever adds one "UI Widget" QAction to "PPC". Left unpopulated here rather than
        ## refreshed eagerly — collect_menus() does the first refresh, same reasoning as
        ## ProcessingManager: every element mock in the test suite's shared fixtures would
        ## otherwise need get_menu() stubbed just to survive __init__.

    ## @brief Return widgets that only consume data (output_type is None).
    def get_plot_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is None]

    ## @brief Return widgets that also produce output (output_type is SetPoint).
    def get_input_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is SetPoint]

    ## @brief Return all elements by key for selective lookup in Wiring.
    ## @note self._elements is stored as dict[str, object] (T103's known typing gap —
    ## Entry Points-loaded instances have no common static type); cast here documents that
    ## Wiring's actual runtime requirement is narrower (FieldConsumer) without pretending
    ## the whole class is typed that way yet.
    def get_elements(self) -> dict[str, FieldConsumer]:
        return cast(dict[str, FieldConsumer], self._elements)

    ## @brief Return the connection table: {ui_key: [field_name, ...]}.
    ## Used by Wiring to connect each element to its declared filter source(s).
    def get_subscriptions(self) -> dict[str, list[str]]:
        return self._subscriptions

    ## @brief Replace a single entry's field list with one field (runtime only, not persisted).
    ## @note Input widgets are always single-field (one setpoint tag) — this is the only
    ## subscription mutation path in the app today (QtInputTemplate's "Set Field..." dialog),
    ## so it stays scalar rather than exposing list-editing nobody needs yet. Mirrors
    ## Connector's set_settings()/save_settings() split — call save_subscriptions() separately
    ## to persist, then Wiring.reset() + resolve() to apply the change.
    def set_subscription(self, key: str, field: str):
        self._subscriptions[key] = [field]

    ## @brief Replace a single entry's field list with several fields (runtime only, not
    ## persisted). Counterpart to set_subscription() for elements that can display more than
    ## one field at once (e.g. QtDisplayBoard's "Subscribe to..." dialog).
    def set_subscriptions(self, key: str, fields: list[str]):
        self._subscriptions[key] = list(fields)

    ## @brief Write the current connection table to QSettings.
    def save_subscriptions(self, s: QSettings) -> None:
        for key, fields in self._subscriptions.items():
            s.setValue(f"ui/subscriptions/{key}", fields)

    ## @brief Instantiate and register one new UI element instance at runtime — the live
    ## counterpart to the instance list __init__ bootstraps from.
    ## @note No load_settings() counterpart — UI elements have none (only the subscription
    ## table). Seeds it from UI_CONFIG's "subscribe" default the same way __init__'s tail loop
    ## does, checking for a persisted override under this key first (relevant if the same key
    ## was used before and removed — save_subscriptions() never retroactively clears a stale
    ## entry, matching ModuleRegistry._remove_instance()'s own QSettings cleanup for the type's
    ## OTHER settings, just not this one, which UiElementManager alone owns).
    ## @return The new instance, or None if type_ isn't a registered Entry Point.
    def add_instance(self, key: str, type_: str):
        available = ModuleLoader.available('ppc.ui_elements')
        if type_ not in available:
            return None
        cfg = dict(UI_CONFIG.get(type_, {}))
        if 'subscribe' in cfg:
            default_subscribe = list(cfg.pop('subscribe'))
            self._subscriptions[key] = settings_list(
                app_settings(), f"ui/subscriptions/{key}", default_subscribe)
        element = available[type_](**cfg)
        self._elements[key] = element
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

    ## @brief Return the persistent "UI Widget" QMenu — always the same object, so ModuleManager
    ## only ever adds it to "PPC" once — its content can change live after startup.
    def collect_menus(self) -> list:
        self._refresh_menu()
        return [self._menu]

    ## @brief Rebuild the "UI Widget" menu's content from the current element list. Called at
    ## first collect_menus() and again on every add_instance()/remove_instance() —
    ## eager, not lazy-on-open, since the menu is hidden via menuAction().setVisible() when
    ## empty and a hidden QMenu can never fire its own aboutToShow. Mirrors
    ## ProcessingManager._refresh_menu().
    def _refresh_menu(self):
        self._menu.clear()
        for e in self._elements.values():
            if hasattr(e, 'get_menu') and (m := e.get_menu()) is not None:
                self._menu.addMenu(m)
        self._menu.menuAction().setVisible(not self._menu.isEmpty())
