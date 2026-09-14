# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all UI widgets discovered via Entry Points.

from typing import Protocol, cast
from PySide6.QtCore import QObject, QSettings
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

    ## @brief Collect QMenu contributions from all active UI elements.
    def collect_menus(self) -> list:
        menus = []
        for e in self._elements.values():
            if hasattr(e, 'get_menu') and (m := e.get_menu()) is not None:
                menus.append(m)
        return menus
