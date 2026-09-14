# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Modal checklist dialog — QInputDialog has no multi-select variant.

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QListWidget, QListWidgetItem, QAbstractItemView, QVBoxLayout, QLabel
)


## @brief Modal multi-select dialog: a checkable list of items, some pre-selected.
## Returns the chosen items via get_selected() after exec() == Accepted.
## @ingroup ui
class MultiSelectDialog(QDialog):

    ## @param title    Window title.
    ## @param label    Instruction text shown above the list.
    ## @param items    All selectable items, in display order.
    ## @param selected Items pre-checked on open — must be a subset of items to have an effect.
    ## @param parent   Qt parent object.
    def __init__(self, title: str, label: str, items: list[str], selected: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)

        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for item in items:
            list_item = QListWidgetItem(item)
            self._list.addItem(list_item)
            if item in selected:
                list_item.setSelected(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addWidget(QLabel(label))
        layout.addWidget(self._list)
        layout.addWidget(buttons)
        self.setLayout(layout)

    ## @brief Return the currently checked items, in list order (not selection order).
    def get_selected(self) -> list[str]:
        return [item.text() for item in self._list.selectedItems()]
