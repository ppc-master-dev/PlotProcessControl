# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper around ModuleLoader — first-run setup and runtime module menu.

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction

from ppc.platform.app_identity import app_settings, settings_list
from ppc.managers.module_loader import ModuleLoader
from ppc.managers.module_setup_dialog import ModuleSetupDialog


## @brief Single source of truth for which modules are active.
## Opens the setup dialog on first run; provides a runtime "Modules" menu
## that persists selection to QSettings. Changes take effect on next startup.
## @ingroup managers
class ModuleRegistry(QObject):

    def __init__(self, parent=None):
        super().__init__(parent)

    ## @brief Show setup dialog if no module selection exists in QSettings.
    ## On cancel: write all available modules as default so the dialog
    ## does not reappear on the next startup.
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
        s.setValue("modules/processors", proc)
        s.setValue("modules/ui_elements", ui)

    ## @brief Return a "Modules" QMenu with checkable actions per available module.
    ## Toggling an action writes to QSettings. Restart required to apply.
    def get_menu(self) -> QMenu:
        s = app_settings()
        active_conn = settings_list(s, "modules/connectors", [])
        active_proc = settings_list(s, "modules/processors", [])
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
        for key in ModuleLoader.available('ppc.processors'):
            act = QAction(key, proc_menu)
            act.setCheckable(True)
            act.setChecked(key in active_proc)
            act.toggled.connect(lambda checked, k=key: self._toggle("modules/processors", k, checked))
            proc_menu.addAction(act)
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
