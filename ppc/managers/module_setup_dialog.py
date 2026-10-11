# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief First-run dialog for selecting active Connector, Processor and UI Element modules.

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QGroupBox, QCheckBox, QDialogButtonBox
)


## @brief Presents available Entry Point modules as checkboxes.
## Shown on first run when QSettings has no module selection yet.
## All modules are pre-checked by default.
class ModuleSetupDialog(QDialog):

    ## @param available_connectors  Connector Entry Point keys to offer, all pre-checked.
    ## @param available_processors  Processor Entry Point keys to offer, all pre-checked.
    ## @param available_ui_elements UI Element Entry Point keys to offer, all pre-checked.
    ## @param parent Qt parent widget.
    def __init__(self, available_connectors: list[str], available_processors: list[str],
                 available_ui_elements: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Module Setup"))
        self._conn_checks: dict[str, QCheckBox] = {}
        self._proc_checks: dict[str, QCheckBox] = {}
        self._ui_checks: dict[str, QCheckBox] = {}

        layout = QVBoxLayout(self)

        conn_group = QGroupBox(self.tr("Connectors"))
        conn_layout = QVBoxLayout(conn_group)
        for key in available_connectors:
            cb = QCheckBox(key)
            cb.setChecked(True)
            self._conn_checks[key] = cb
            conn_layout.addWidget(cb)
        layout.addWidget(conn_group)

        proc_group = QGroupBox(self.tr("Processors"))
        proc_layout = QVBoxLayout(proc_group)
        for key in available_processors:
            cb = QCheckBox(key)
            cb.setChecked(True)
            self._proc_checks[key] = cb
            proc_layout.addWidget(cb)
        layout.addWidget(proc_group)

        ui_group = QGroupBox(self.tr("UI Elements"))
        ui_layout = QVBoxLayout(ui_group)
        for key in available_ui_elements:
            cb = QCheckBox(key)
            cb.setChecked(True)
            self._ui_checks[key] = cb
            ui_layout.addWidget(cb)
        layout.addWidget(ui_group)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)




    ## @brief Return the Connector Entry Point keys left checked.
    def get_active_connectors(self) -> list[str]:
        return [k for k, cb in self._conn_checks.items() if cb.isChecked()]

    ## @brief Return the Processor Entry Point keys left checked.
    def get_active_processors(self) -> list[str]:
        return [k for k, cb in self._proc_checks.items() if cb.isChecked()]

    ## @brief Return the UI Element Entry Point keys left checked.
    def get_active_ui_elements(self) -> list[str]:
        return [k for k, cb in self._ui_checks.items() if cb.isChecked()]
