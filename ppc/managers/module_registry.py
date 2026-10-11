# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper around ModuleLoader — first-run setup and runtime module menu.

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu, QInputDialog, QMessageBox
from PySide6.QtGui import QAction

from ppc.platform.app_identity import app_settings, settings_list, read_instances, write_instances
from ppc.managers.module_loader import ModuleLoader
from ppc.managers.module_setup_dialog import ModuleSetupDialog
from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog
from ppc.config import PROCESSOR_CONFIG, UI_CONFIG


## @brief Single source of truth for which modules are active.
## Opens the setup dialog on first run; provides a runtime "Modules" menu
## that persists selection to QSettings.
## @note All three domains take effect live: processorAdded/processorRemoved,
## uiElementAdded/uiElementRemoved and connectorToggled let ModuleManager instantiate/tear
## down and re-resolve Wiring immediately — see ModuleManager._on_processor_added()/
## _on_processor_removed(), _on_ui_element_added()/_on_ui_element_removed() and
## _on_connector_toggled(). No module selection in the "Modules" menu requires a restart
## anymore, hence no "requires a restart" notice in it.
## @ingroup managers
class ModuleRegistry(QObject):

    processorAdded    = Signal(str, str)  ##< (key, type) — emitted after a new Processor
    ## instance is persisted via "Add ...", so ModuleManager can instantiate it live.

    processorRemoved  = Signal(str)       ##< (key) — emitted after a Processor instance is
    ## removed via "Remove Processor...", so ModuleManager can tear it down live.

    uiElementAdded    = Signal(str, str)  ##< (key, type) — UI Element counterpart to
    ## processorAdded.

    uiElementRemoved  = Signal(str)       ##< (key) — UI Element counterpart to processorRemoved.

    connectorToggled  = Signal(str, bool) ##< (type, active) — emitted after a Connector
    ## checkbox is toggled, so ModuleManager can instantiate/tear it down live. Connectors are
    ## single-instance-per-type (see check_first_run()'s note), so type doubles as identity —
    ## no separate key like processorAdded/uiElementAdded carry.


    ## @brief Builds the persistent "Modules" menu and its three domain submenus once;
    ## get_menu() refreshes their contents on every open instead of rebuilding from scratch,
    ## so live changes (Processor add/remove) show up without needing a fresh menu object.
    def __init__(self, parent=None):
        super().__init__(parent)
        self._menu: QMenu | None = None
        self._conn_menu: QMenu | None = None
        self._proc_menu: QMenu | None = None
        self._ui_menu: QMenu | None = None
        self._field_source: Callable[[], list[str]] | None = None  ##< Set post-construction
        ## via set_field_source() — live list of fields arriving from Connectors, offered as a
        ## multi-selection when adding a type with a "field" bootstrap kwarg. None until then.


    ## @brief Give "Add ..." a live source of incoming field names.
    ## @note Setter, not a constructor param — ModuleManager builds this registry (and runs
    ## check_first_run()) before Wiring exists; it calls this once Wiring is constructed.
    def set_field_source(self, source: Callable[[], list[str]]):
        self._field_source = source


    ## @brief Show setup dialog if no module selection exists in QSettings.
    ## On cancel: write all available modules as default so the dialog
    ## does not reappear on the next startup.
    ## @note Processors and UI Elements persist as instances ({key, type} pairs,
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




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return the persistent "Modules" QMenu, building it (and its three domain
    ## submenus) on first call. Content is (re)populated by _refresh_menu(), connected to
    ## aboutToShow so every reopen reflects the current QSettings/live state — needed so a live
    ## Processor add/remove shows up without a fresh menu object.
    def get_menu(self) -> QMenu:
        if self._menu is None:
            self._menu = QMenu()
            self._conn_menu = QMenu(self._menu)
            self._proc_menu = QMenu(self._menu)
            self._ui_menu   = QMenu(self._menu)
            self._set_menu_titles()
            self._menu.addMenu(self._conn_menu)
            self._menu.addMenu(self._proc_menu)
            self._menu.addMenu(self._ui_menu)
            self._menu.aboutToShow.connect(self._refresh_menu)
            self._refresh_menu()
        return self._menu


    ## @brief Re-apply the translated menu titles on a runtime language change. The entries
    ## themselves are rebuilt translated on every aboutToShow.
    def retranslate_menu(self):
        if self._menu is not None:
            self._set_menu_titles()


    ## @brief Set the translated titles of "Modules" and its three domain submenus.
    def _set_menu_titles(self):
        assert self._menu is not None and self._conn_menu is not None
        assert self._proc_menu is not None and self._ui_menu is not None
        self._menu.setTitle(self.tr("Modules"))
        self._conn_menu.setTitle(self.tr("Connectors"))
        self._proc_menu.setTitle(self.tr("Processors"))
        self._ui_menu.setTitle(self.tr("UI Elements"))


    ## @brief Repopulate the three persistent domain submenus from current QSettings state.
    ## Clears each submenu's actions rather than recreating the QMenu objects themselves —
    ## avoids leaking a QMenu per refresh (submenus are actions' parents; clear() only drops
    ## the leaf QActions added here, none of which wrap further submenus).
    ## @note Processors and UI Elements each list one row per existing *instance*
    ## (not per type) plus "Add <type>..." and "Remove ..." actions — the multi-instance
    ## model. Connectors stay one-checkbox-per-type — no use case yet for more
    ## than one instance of the same Connector type.
    ## @note The "Add ..." label reads the type class's `display_name` class attribute
    ## (e.g. QtDataFilter.display_name = "Filter") if present, falling back to the raw Entry
    ## Point key otherwise — the key stays internal/technical (`data_filter`), the label
    ## user-facing ("Filter"). Instance rows themselves still show the user's own chosen key
    ## (e.g. "data_filter_level") — that name was typed by the user, not an internal leak.
    def _refresh_menu(self):
        assert self._conn_menu is not None and self._proc_menu is not None and self._ui_menu is not None
        s = app_settings()
        active_conn = settings_list(s, "modules/connectors", [])

        self._conn_menu.clear()
        for key in ModuleLoader.available('ppc.connectors'):
            act = QAction(key, self._conn_menu)
            act.setCheckable(True)
            act.setChecked(key in active_conn)
            act.toggled.connect(lambda checked, k=key: self._toggle_connector(k, checked))
            self._conn_menu.addAction(act)

        self._populate_instance_menu(self._proc_menu, "processors/instances", 'ppc.processors',
                                     self._add_processor_instance, self._remove_processor_instance,
                                     self.tr("Remove Processor..."))
        self._populate_instance_menu(self._ui_menu, "ui_elements/instances", 'ppc.ui_elements',
                                     self._add_ui_element_instance, self._remove_ui_element_instance,
                                     self.tr("Remove UI Element..."))


    ## @brief Fill one instance-based domain submenu: a greyed-out row per existing instance
    ## (overview only), an "Add <type>..." action per available type and one "Remove ..."
    ## action covering every instance.
    ## @note Rows are disabled rather than checkable — a checkbox that deletes the instance and
    ## its settings on uncheck was found not discoverable as a removal in live use. Removal goes
    ## through one explicit, confirmed "Remove ..." dialog instead of a per-instance submenu,
    ## which would need its own QMenu per row and leak those on every refresh (clear() only
    ## drops actions, see _refresh_menu()).
    def _populate_instance_menu(self, menu: QMenu, instances_group: str, entry_point_group: str,
                                add: Callable[[str], None], remove: Callable[[str], None],
                                remove_label: str):
        menu.clear()
        keys = [inst["key"] for inst in read_instances(app_settings(), instances_group)]
        for key in keys:
            act = QAction(key, menu)
            act.setEnabled(False)
            menu.addAction(act)
        menu.addSeparator()
        for type_key, cls in ModuleLoader.available(entry_point_group).items():
            display = getattr(cls, 'display_name', type_key)
            act_add = QAction(self.tr("Add {}...").format(display), menu)
            act_add.triggered.connect(lambda checked=False, t=type_key: add(t))
            menu.addAction(act_add)
        act_remove = QAction(remove_label, menu)
        act_remove.setEnabled(bool(keys))
        act_remove.triggered.connect(
            lambda checked=False: self._open_remove_dialog(instances_group, remove_label, remove))
        menu.addAction(act_remove)




    # ── Connector types ───────────────────────────────────────────────────────

    ## @brief Add or remove one key in a persisted active-module list.
    def _toggle(self, setting_key: str, key: str, checked: bool):
        s = app_settings()
        active = settings_list(s, setting_key, [])
        if checked and key not in active:
            active.append(key)
        elif not checked and key in active:
            active.remove(key)
        s.setValue(setting_key, active)


    ## @brief Toggle one Connector type — thin wrapper over _toggle(). Emits connectorToggled
    ## so ModuleManager instantiates/tears it down live instead of on next restart.
    def _toggle_connector(self, type_: str, checked: bool):
        self._toggle("modules/connectors", type_, checked)
        self.connectorToggled.emit(type_, checked)




    # ── Adding instances ──────────────────────────────────────────────────────

    ## @brief Ask for the new instance key(s), then walk through the type's bootstrap kwargs
    ## (e.g. data_filter's field/min_val/max_val/window/max_delta) one dialog at a time,
    ## pre-filled with the type's default. Cancelling anywhere aborts the whole thing; nothing
    ## is persisted until every step is accepted.
    ## @param instances_group QSettings array group, e.g. "processors/instances" or
    ## "ui_elements/instances".
    ## @param type_           Entry Point key of the type being instantiated.
    ## @param type_config     PROCESSOR_CONFIG or UI_CONFIG — bootstrap kwargs keyed by type.
    ## @param dialog_title    Shown on the key prompt, e.g. "Add Processor".
    ## @note "subscribe" (UI_CONFIG only) is skipped outright — it isn't a constructor kwarg
    ## (UiElementManager pops it out before construction) and is list-valued, which
    ## _prompt_bootstrap_values() can't prompt for anyway; a new instance starts from the type's
    ## default subscription, adjustable afterward via the widget's own "Subscribe to..." dialog.
    ## @note With live fields known and a "field" kwarg, one instance per selected field is
    ## created (see _keys_from_field_selection()); otherwise one instance under a typed name.
    ## @return The new instances' keys — empty if cancelled anywhere or the typed key collides
    ## with an existing one — lets a caller (see _add_processor_instance()) know which
    ## live-add signals to emit.
    def _add_instance(self, instances_group: str, type_: str, type_config: dict, dialog_title: str) -> list[str]:
        s = app_settings()
        taken = self._taken_keys(s)
        bootstrap = {k: v for k, v in type_config.get(type_, {}).items() if k != 'subscribe'}

        fields = self._field_source() if self._field_source is not None and 'field' in bootstrap else []
        if fields:
            per_key = self._keys_from_field_selection(dialog_title, type_, fields, taken)
            del bootstrap['field']
            prompt_title_key = type_
        else:
            per_key = self._key_from_name_prompt(dialog_title, type_, taken)
            prompt_title_key = next(iter(per_key), type_)
        if not per_key:
            return []

        values = self._prompt_bootstrap_values(prompt_title_key, bootstrap)
        if values is None:
            return []

        self._persist_instances(s, instances_group, type_, per_key, values)
        return list(per_key)


    ## @brief Let the user pick live fields, one new instance per field, keyed "<type>_<field>".
    ## @return Instance key -> its own bootstrap values ({"field": field}); empty if cancelled
    ## or nothing selected.
    ## @note The one exception to _add_instance() staying type-agnostic. One instance per field
    ## rather than one over several fields: range/window/outlier threshold describe a single
    ## physical signal and have no meaningful shared value across e.g. °C and bar.
    ## @note Adds every key it hands out to taken, so two selected fields can't collide either.
    def _keys_from_field_selection(self, dialog_title: str, type_: str, fields: list[str],
                                   taken: set[str]) -> dict[str, dict]:
        dialog = MultiSelectDialog(dialog_title, "Fields (one instance each):", fields, [])
        if not dialog.exec() or not dialog.get_selected():
            return {}
        per_key: dict[str, dict] = {}
        for field in dialog.get_selected():
            candidate = f"{type_}_{field}"
            key = candidate if candidate not in taken else self._unique_instance_key(candidate, taken)
            taken.add(key)
            per_key[key] = {"field": field}
        return per_key


    ## @brief Prompt for one instance name, suggesting the type key (or a free variant of it).
    ## Fallback when no live fields are known yet (nothing received) or the type has no "field".
    ## @return {key: {}}, or empty if cancelled.
    def _key_from_name_prompt(self, dialog_title: str, type_: str, taken: set[str]) -> dict[str, dict]:
        suggested = type_ if type_ not in taken else self._unique_instance_key(type_, taken)
        key = self._prompt_instance_key(dialog_title, suggested, taken)
        return {} if key is None else {key: {}}


    ## @brief Prompt for each bootstrap kwarg in turn; see _prompt_bootstrap_value() for the
    ## per-type dialog.
    ## @return Kwarg name -> entered value, or None if any prompt was cancelled.
    ## @note Generic over the value types (str/bool/int/float/None) rather than knowing what
    ## "field"/"min_val" mean — this is what lets it work for any module type, at the cost of
    ## only supporting scalar kwargs (a list- or dict-valued one isn't promptable this way).
    def _prompt_bootstrap_values(self, instance_key: str, bootstrap: dict) -> dict | None:
        values = {}
        for field_name, default in bootstrap.items():
            value, ok = self._prompt_bootstrap_value(instance_key, field_name, default)
            if not ok:
                return None
            values[field_name] = value
        return values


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


    ## @brief Append the new instances to the persisted list and write each one's bootstrap
    ## values into its own settings group — shared values first, its own (e.g. "field") on top.
    @staticmethod
    def _persist_instances(s, instances_group: str, type_: str, per_key: dict[str, dict], values: dict):
        instances = read_instances(s, instances_group)
        instances.extend({"key": key, "type": type_} for key in per_key)
        write_instances(s, instances_group, instances)
        for key, own_values in per_key.items():
            for field_name, value in (values | own_values).items():
                s.setValue(f"{key}/{field_name}", value)


    ## @brief Add new Processor instance(s) — thin wrapper over _add_instance(). Emits
    ## processorAdded per instance so ModuleManager instantiates them live instead of on next
    ## restart.
    def _add_processor_instance(self, type_: str):
        for key in self._add_instance("processors/instances", type_, PROCESSOR_CONFIG, "Add Processor"):
            self.processorAdded.emit(key, type_)


    ## @brief Add a new UI Element instance — thin wrapper over _add_instance(). Emits
    ## uiElementAdded so ModuleManager instantiates it live instead of on next restart.
    ## @note Seeds the display name with the instance key unless the type already prompted for
    ## one (e.g. input_t_set's "name") — otherwise every instance of a type shows the
    ## constructor default ("Plotmenu" for every plot) and their menus are indistinguishable.
    def _add_ui_element_instance(self, type_: str):
        s = app_settings()
        for key in self._add_instance("ui_elements/instances", type_, UI_CONFIG, "Add UI Element"):
            if not s.contains(f"{key}/name"):
                s.setValue(f"{key}/name", key)
            self.uiElementAdded.emit(key, type_)




    # ── Removing instances ────────────────────────────────────────────────────

    ## @brief Let the user pick instances to remove, confirm, then remove each via `remove`.
    ## Reads the instance list fresh rather than from the menu build — it may have changed since.
    def _open_remove_dialog(self, instances_group: str, title: str, remove: Callable[[str], None]):
        keys = [inst["key"] for inst in read_instances(app_settings(), instances_group)]
        dialog = MultiSelectDialog(title.rstrip("."), "Instances:", keys, [])
        if not dialog.exec() or not dialog.get_selected():
            return
        selected = dialog.get_selected()
        answer = QMessageBox.question(
            None, title.rstrip("."),
            "Remove " + ", ".join(selected) + "?\nTheir settings are deleted as well.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        for key in selected:
            remove(key)


    ## @brief Remove one instance from the given persisted instance list and clear its own
    ## settings group — a removed instance's stale bootstrap values shouldn't resurface if the
    ## same key is ever reused.
    def _remove_instance(self, instances_group: str, key: str):
        s = app_settings()
        instances = [inst for inst in read_instances(s, instances_group) if inst["key"] != key]
        write_instances(s, instances_group, instances)
        s.remove(key)


    ## @brief Remove one Processor instance — thin wrapper over _remove_instance(). Emits
    ## processorRemoved so ModuleManager tears it down live instead of on next restart.
    def _remove_processor_instance(self, key: str):
        self._remove_instance("processors/instances", key)
        self.processorRemoved.emit(key)

    ## @brief Remove one UI Element instance — thin wrapper over _remove_instance().
    ## Emits uiElementRemoved so ModuleManager tears it down live instead of on next restart.
    def _remove_ui_element_instance(self, key: str):
        self._remove_instance("ui_elements/instances", key)
        self.uiElementRemoved.emit(key)




    # ── Instance names ────────────────────────────────────────────────────────

    ## @brief Every name a new instance must not take: instance keys of both domains, every
    ## existing top-level settings group, and every Connector type.
    ## @note An instance key *is* its top-level QSettings group — a key matching another
    ## domain's instance would share that one's settings, and one matching e.g. "mqtt" would
    ## write into the connector's group and wipe it on "Remove ..." (_remove_instance()).
    ## Connector types are listed explicitly since a never-configured connector has no group yet.
    @staticmethod
    def _taken_keys(s) -> set[str]:
        taken = set(s.childGroups()) | set(ModuleLoader.available('ppc.connectors'))
        for group in ("processors/instances", "ui_elements/instances"):
            taken |= {inst["key"] for inst in read_instances(s, group)}
        return taken


    ## @brief Prompt for an instance name until it is valid or the user cancels — a rejected
    ## name is explained and offered again for editing instead of silently aborting the add.
    ## @return The accepted name, None on cancel.
    @staticmethod
    def _prompt_instance_key(title: str, suggested: str, taken: set[str]) -> str | None:
        text = suggested
        while True:
            key, ok = QInputDialog.getText(None, title, "Instance name:", text=text)
            if not ok:
                return None
            key = key.strip()
            if not key:
                problem = "The name must not be empty."
            elif "/" in key or "\\" in key:
                problem = "The name must not contain '/' or '\\'."
            elif key in taken:
                problem = f"'{key}' is already in use."
            else:
                return key
            QMessageBox.warning(None, title, problem)
            text = key


    ## @brief First free key of the form type_ + "_N", counting N up from 2.
    @staticmethod
    def _unique_instance_key(type_: str, existing: set[str]) -> str:
        i = 2
        while f"{type_}_{i}" in existing:
            i += 1
        return f"{type_}_{i}"
