# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Manages all UI widgets discovered via Entry Points.

from PySide6.QtCore import QObject, QSettings
from ppc.platform.app_identity import app_settings, settings_list
from ppc.managers.module_loader import ModuleLoader
from ppc.config import UI_DEFAULTS, UI_CONFIG
from ppc.contracts import SetPoint


## @brief Owns and manages all active UI widgets (plots and inputs).
## Mirrors the ConnectorManager/ProcessingManager pattern — widgets are discovered via
## Entry Points ("ppc.ui_elements") and configured from QSettings and _UI_CONFIG.
## Splits elements into plot widgets (output_type is None) and input widgets
## (output_type is SetPoint) using the contract declarations from @ref contracts.
## Exposes get_subscriptions() for Wiring — the configurable table of which element
## subscribes to which filter field.
## @ingroup managers
class UiElementManager(QObject):

    ## @brief Instantiate the active UI elements from QSettings (modules/ui_elements).
    ## @note QSettings returns a plain str instead of a list when only one entry was saved; normalized to a list here.
    ## @note "subscribe" is stripped from each element's config before passing kwargs to the constructor.
    def __init__(self, parent=None):
        super().__init__(parent)
        s = app_settings()
        active = settings_list(s, "modules/ui_elements", UI_DEFAULTS)

        available = ModuleLoader.available('ppc.ui_elements')
        self._elements: dict[str, object] = {}
        self._subscriptions: dict[str, str] = {}

        for key in active:
            if key not in available:
                continue
            cfg = dict(UI_CONFIG.get(key, {}))
            if 'subscribe' in cfg:
                self._subscriptions[key] = cfg.pop('subscribe')
            self._elements[key] = available[key](**cfg)

        s.beginGroup("ui/subscriptions")
        for key in s.childKeys():
            if key in self._subscriptions:
                self._subscriptions[key] = s.value(key)
        s.endGroup()

    ## @brief Return widgets that only consume data (output_type is None).
    def get_plot_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is None]

    ## @brief Return widgets that also produce output (output_type is SetPoint).
    def get_input_widgets(self) -> list:
        return [e for e in self._elements.values() if e.output_type is SetPoint]

    ## @brief Return all elements by key for selective lookup in Wiring.
    def get_elements(self) -> dict:
        return self._elements

    ## @brief Return the connection table: {ui_key: field_name}.
    ## Used by Wiring to connect each element to its declared filter source.
    def get_subscriptions(self) -> dict:
        return self._subscriptions

    ## @brief Update a single entry in the connection table (runtime only, not persisted).
    ## @note Mirrors Connector's set_settings()/save_settings() split — call save_subscriptions()
    ## separately to persist, then Wiring.reset() + resolve() to apply the change.
    def set_subscription(self, key: str, field: str):
        self._subscriptions[key] = field

    ## @brief Write the current connection table to QSettings.
    def save_subscriptions(self, s: QSettings) -> None:
        s.beginGroup("ui/subscriptions")
        for key, field in self._subscriptions.items():
            s.setValue(key, field)
        s.endGroup()

    ## @brief Collect QMenu contributions from all active UI elements.
    def collect_menus(self) -> list:
        menus = []
        for e in self._elements.values():
            if hasattr(e, 'get_menu') and (m := e.get_menu()) is not None:
                menus.append(m)
        return menus
