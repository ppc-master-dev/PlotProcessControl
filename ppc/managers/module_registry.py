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
from ppc.config import PROCESSOR_CONFIG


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
    ## @note Processors persist as instances (T089: {key, type} pairs, one instance per
    ## selected type by default, key == type) rather than a flat type list — Connectors and
    ## UI Elements are unaffected, still one-instance-per-type via the flat list.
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
        s.setValue("modules/ui_elements", ui)
        write_instances(s, "processors/instances", [{"key": t, "type": t} for t in proc])

    ## @brief Return a "Modules" QMenu with checkable actions per available module.
    ## Toggling an action writes to QSettings. Restart required to apply.
    ## @note Processors show one checkable row per existing *instance* (not per type) plus
    ## an "Add <type>..." action per available type — T089's multi-instance model. Connectors
    ## and UI Elements stay one-checkbox-per-type; neither currently has a use case for more
    ## than one instance of the same type.
    def get_menu(self) -> QMenu:
        s = app_settings()
        active_conn = settings_list(s, "modules/connectors", [])
        active_ui   = settings_list(s, "modules/ui_elements", [])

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
        for type_key in ModuleLoader.available('ppc.processors'):
            act_add = QAction(f"Add {type_key}...", proc_menu)
            act_add.triggered.connect(lambda checked=False, t=type_key: self._add_processor_instance(t))
            proc_menu.addAction(act_add)
        menu.addMenu(proc_menu)

        ui_menu = QMenu("UI Elements", menu)
        for key in ModuleLoader.available('ppc.ui_elements'):
            act = QAction(key, ui_menu)
            act.setCheckable(True)
            act.setChecked(key in active_ui)
            act.toggled.connect(lambda checked, k=key: self._toggle("modules/ui_elements", k, checked))
            ui_menu.addAction(act)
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

    ## @brief Prompt for a unique instance name, then walk through PROCESSOR_CONFIG's bootstrap
    ## kwargs for the type (e.g. data_filter's field/min_val/max_val) one dialog at a time,
    ## pre-filled with the type's default. Cancelling anywhere — the name or any later field —
    ## aborts the whole thing; nothing is persisted until every step is accepted.
    ## @note Generic over the bootstrap dict's value types (str/bool/int/float) rather than
    ## knowing what "field"/"min_val" mean — this is what lets it work for any future Processor
    ## type without ModuleRegistry needing type-specific knowledge, at the cost of only
    ## supporting scalar kwargs (a list- or dict-valued bootstrap kwarg isn't promptable this way).
    def _add_processor_instance(self, type_: str):
        s = app_settings()
        instances = read_instances(s, "processors/instances")
        existing_keys = {inst["key"] for inst in instances}
        suggested = type_ if type_ not in existing_keys else self._unique_processor_key(type_, existing_keys)
        key, ok = QInputDialog.getText(None, "Add Processor", "Instance name:", text=suggested)
        if not ok or not key or key in existing_keys:
            return

        values = {}
        for field_name, default in PROCESSOR_CONFIG.get(type_, {}).items():
            value, ok = self._prompt_bootstrap_value(key, field_name, default)
            if not ok:
                return
            values[field_name] = value

        instances.append({"key": key, "type": type_})
        write_instances(s, "processors/instances", instances)
        for field_name, value in values.items():
            s.setValue(f"{key}/{field_name}", value)

    ## @brief Prompt for one bootstrap kwarg, choosing the QInputDialog variant by the default
    ## value's type. bool is checked before int — bool is a subclass of int in Python, and a
    ## True/False default should not turn into a spinbox.
    @staticmethod
    def _prompt_bootstrap_value(instance_key: str, field_name: str, default):
        title = f"Configure {instance_key}"
        if isinstance(default, bool):
            choice = QInputDialog.getItem(
                None, title, f"{field_name}:", ["True", "False"],
                0 if default else 1, editable=False)
            value, ok = choice
            return (value == "True"), ok
        if isinstance(default, float):
            return QInputDialog.getDouble(None, title, f"{field_name}:", default, -1e6, 1e6, 2)
        if isinstance(default, int):
            return QInputDialog.getInt(None, title, f"{field_name}:", default, -2_147_483_648, 2_147_483_647)
        return QInputDialog.getText(None, title, f"{field_name}:", text=str(default))

    ## @brief Remove one processor instance from the persisted instance list and clear its
    ## own settings group — a removed instance's stale field/bounds shouldn't resurface if the
    ## same key is ever reused.
    def _remove_processor_instance(self, key: str):
        s = app_settings()
        instances = [inst for inst in read_instances(s, "processors/instances") if inst["key"] != key]
        write_instances(s, "processors/instances", instances)
        s.remove(key)

    @staticmethod
    def _unique_processor_key(type_: str, existing: set[str]) -> str:
        i = 2
        while f"{type_}_{i}" in existing:
            i += 1
        return f"{type_}_{i}"
