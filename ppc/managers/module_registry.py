# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper around ModuleLoader — first-run setup and runtime module menu.

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction

from ppc.platform.app_identity import app_settings, settings_list, read_instances, write_instances
from ppc.managers.module_loader import ModuleLoader
from ppc.managers.module_setup_dialog import ModuleSetupDialog
from ppc.config import PROCESSOR_CONFIG, UI_CONFIG


## @brief Single source of truth for which modules are active.
## Opens the setup dialog on first run; provides a runtime "Modules" menu
## that persists selection to QSettings. Changes take effect on next startup.
## @ingroup managers
class ModuleRegistry(QObject):

    ## @brief No state of its own — everything is read fresh from QSettings on each call.
    def __init__(self, parent=None):
        super().__init__(parent)

    ## @brief Show setup dialog if no module selection exists in QSettings.
    ## On cancel: write all available modules as default so the dialog
    ## does not reappear on the next startup.
    ## @note Processors and UI Elements persist as instances (T089/T123: {key, type} pairs,
    ## one instance per selected type by default, key == type) rather than a flat type list —
    ## Connectors are unaffected, still one-instance-per-type via the flat list (no real
    ## use case yet for a second instance of the same Connector type).
    def check_first_run(self, parent_widget=None):
        s = app_settings()
        if s.contains("modules/connectors"):
            return
        available_conn = list(ModuleLoader.available('ppc.connectors').keys())
        available_proc = list(ModuleLoader.available('ppc.processors').keys())
        available_ui   = list(ModuleLoader.available('ppc.ui_elements').keys())
        dialog = ModuleSetupDialog(available_conn, available_proc, available_ui, parent=parent_widget)
        if dialog.exec():
            conn = dialog.get_active_connectors()
            proc = dialog.get_active_processors()
            ui   = dialog.get_active_ui_elements()
        else:
            conn = available_conn
            proc = available_proc
            ui   = available_ui
        s.setValue("modules/connectors", conn)
        write_instances(s, "processors/instances", [{"key": t, "type": t} for t in proc])
        write_instances(s, "ui_elements/instances", [{"key": t, "type": t} for t in ui])

    ## @brief Return a "Modules" QMenu with checkable actions per available module.
    ## Toggling an action writes to QSettings. Restart required to apply.
    ## @note Processors and UI Elements each show one checkable row per existing *instance*
    ## (not per type) plus an "Add <type>..." action per available type — T089/T123's
    ## multi-instance model. Connectors stay one-checkbox-per-type — no use case yet for more
    ## than one instance of the same Connector type.
    ## @note The "Add ..." label reads the type class's `display_name` class attribute
    ## (e.g. QtDataFilter.display_name = "Filter") if present, falling back to the raw Entry
    ## Point key otherwise — the key stays internal/technical (`data_filter`), the label
    ## user-facing ("Filter"). Instance rows themselves still show the user's own chosen key
    ## (e.g. "data_filter_level") — that name was typed by the user, not an internal leak.
    def get_menu(self) -> QMenu:
        s = app_settings()
        active_conn = settings_list(s, "modules/connectors", [])

        menu = QMenu("Modules")

        conn_menu = QMenu("Connectors", menu)
        for key in ModuleLoader.available('ppc.connectors'):
            act = QAction(key, conn_menu)
            act.setCheckable(True)
            act.setChecked(key in active_conn)
            act.toggled.connect(lambda checked, k=key: self._toggle("modules/connectors", k, checked))
            conn_menu.addAction(act)
        menu.addMenu(conn_menu)

        proc_menu = QMenu("Processors", menu)
        for inst in read_instances(s, "processors/instances"):
            act = QAction(inst["key"], proc_menu)
            act.setCheckable(True)
            act.setChecked(True)  # presence in the instance list is what "active" means
            act.toggled.connect(
                lambda checked, k=inst["key"]: None if checked else self._remove_processor_instance(k))
            proc_menu.addAction(act)
        proc_menu.addSeparator()
        for type_key, cls in ModuleLoader.available('ppc.processors').items():
            display = getattr(cls, 'display_name', type_key)
            act_add = QAction(f"Add {display}...", proc_menu)
            act_add.triggered.connect(lambda checked=False, t=type_key: self._add_processor_instance(t))
            proc_menu.addAction(act_add)
        menu.addMenu(proc_menu)

        ui_menu = QMenu("UI Elements", menu)
        for inst in read_instances(s, "ui_elements/instances"):
            act = QAction(inst["key"], ui_menu)
            act.setCheckable(True)
            act.setChecked(True)  # presence in the instance list is what "active" means
            act.toggled.connect(
                lambda checked, k=inst["key"]: None if checked else self._remove_ui_element_instance(k))
            ui_menu.addAction(act)
        ui_menu.addSeparator()
        for type_key, cls in ModuleLoader.available('ppc.ui_elements').items():
            display = getattr(cls, 'display_name', type_key)
            act_add = QAction(f"Add {display}...", ui_menu)
            act_add.triggered.connect(lambda checked=False, t=type_key: self._add_ui_element_instance(t))
            ui_menu.addAction(act_add)
        menu.addMenu(ui_menu)

        menu.addSeparator()
        info = QAction("Restart required to apply changes", menu)
        info.setEnabled(False)
        menu.addAction(info)

        return menu

    def _toggle(self, setting_key: str, key: str, checked: bool):
        s = app_settings()
        active = settings_list(s, setting_key, [])
        if checked and key not in active:
            active.append(key)
        elif not checked and key in active:
            active.remove(key)
        s.setValue(setting_key, active)

    ## @brief Prompt for a unique instance name, then walk through the type's bootstrap kwargs
    ## (e.g. data_filter's field/min_val/max_val/window/max_delta) one dialog at a time,
    ## pre-filled with the type's default. Cancelling anywhere — the name or any later field —
    ## aborts the whole thing; nothing is persisted until every step is accepted.
    ## @param instances_group QSettings array group, e.g. "processors/instances" or
    ## "ui_elements/instances" (T123).
    ## @param type_           Entry Point key of the type being instantiated.
    ## @param type_config     PROCESSOR_CONFIG or UI_CONFIG — bootstrap kwargs keyed by type.
    ## @param dialog_title    Shown on the "Instance name" prompt, e.g. "Add Processor".
    ## @note Generic over the bootstrap dict's value types (str/bool/int/float/None) rather than
    ## knowing what "field"/"min_val" mean — this is what lets it work for any module type
    ## without ModuleRegistry needing type-specific knowledge, at the cost of only supporting
    ## scalar kwargs (a list- or dict-valued bootstrap kwarg isn't promptable this way). A
    ## `None` default is treated as Optional[float] (e.g. data_filter's `max_delta`) — the only
    ## shape that currently needs it. "subscribe" (UI_CONFIG only) is skipped outright — it
    ## isn't a constructor kwarg (UiElementManager pops it out before construction) and is
    ## list-valued, which this loop can't prompt for anyway; a new instance starts from the
    ## type's default subscription, adjustable afterward via the widget's own "Subscribe to..."
    ## dialog (T123).
    def _add_instance(self, instances_group: str, type_: str, type_config: dict, dialog_title: str):
        s = app_settings()
        instances = read_instances(s, instances_group)
        existing_keys = {inst["key"] for inst in instances}
        suggested = type_ if type_ not in existing_keys else self._unique_instance_key(type_, existing_keys)
        key, ok = QInputDialog.getText(None, dialog_title, "Instance name:", text=suggested)
        if not ok or not key or key in existing_keys:
            return

        values = {}
        for field_name, default in type_config.get(type_, {}).items():
            if field_name == 'subscribe':
                continue
            value, ok = self._prompt_bootstrap_value(key, field_name, default)
            if not ok:
                return
            values[field_name] = value

        instances.append({"key": key, "type": type_})
        write_instances(s, instances_group, instances)
        for field_name, value in values.items():
            s.setValue(f"{key}/{field_name}", value)

    ## @brief Add a new Processor instance — thin wrapper over _add_instance().
    def _add_processor_instance(self, type_: str):
        self._add_instance("processors/instances", type_, PROCESSOR_CONFIG, "Add Processor")

    ## @brief Add a new UI Element instance — thin wrapper over _add_instance() (T123).
    def _add_ui_element_instance(self, type_: str):
        self._add_instance("ui_elements/instances", type_, UI_CONFIG, "Add UI Element")

    ## @brief Prompt for one bootstrap kwarg, choosing the QInputDialog variant by the default
    ## value's type. bool is checked before int — bool is a subclass of int in Python, and a
    ## True/False default should not turn into a spinbox. A `None` default is prompted as free
    ## text instead of getDouble — getDouble has no way to represent "disabled" — empty text
    ## keeps it None, invalid (non-empty, non-numeric) text is treated like Cancel.
    @staticmethod
    def _prompt_bootstrap_value(instance_key: str, field_name: str, default):
        title = f"Configure {instance_key}"
        if isinstance(default, bool):
            choice = QInputDialog.getItem(
                None, title, f"{field_name}:", ["True", "False"],
                0 if default else 1, editable=False)
            value, ok = choice
            return (value == "True"), ok
        if default is None:
            text, ok = QInputDialog.getText(None, title, f"{field_name} (empty = disabled):", text="")
            if not ok:
                return "", False
            text = text.strip()
            if not text:
                return "", True
            try:
                return float(text), True
            except ValueError:
                return "", False
        if isinstance(default, float):
            return QInputDialog.getDouble(None, title, f"{field_name}:", default, -1e6, 1e6, 2)
        if isinstance(default, int):
            return QInputDialog.getInt(None, title, f"{field_name}:", default, -2_147_483_648, 2_147_483_647)
        return QInputDialog.getText(None, title, f"{field_name}:", text=str(default))

    ## @brief Remove one instance from the given persisted instance list and clear its own
    ## settings group — a removed instance's stale bootstrap values shouldn't resurface if the
    ## same key is ever reused.
    def _remove_instance(self, instances_group: str, key: str):
        s = app_settings()
        instances = [inst for inst in read_instances(s, instances_group) if inst["key"] != key]
        write_instances(s, instances_group, instances)
        s.remove(key)

    ## @brief Remove one Processor instance — thin wrapper over _remove_instance().
    def _remove_processor_instance(self, key: str):
        self._remove_instance("processors/instances", key)

    ## @brief Remove one UI Element instance — thin wrapper over _remove_instance() (T123).
    def _remove_ui_element_instance(self, key: str):
        self._remove_instance("ui_elements/instances", key)

    @staticmethod
    def _unique_instance_key(type_: str, existing: set[str]) -> str:
        i = 2
        while f"{type_}_{i}" in existing:
            i += 1
        return f"{type_}_{i}"
