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

    ## @param title        Window title.
    ## @param label        Instruction text shown above the list.
    ## @param items        All selectable items, in display order.
    ## @param selected     Items pre-checked on open — must be a subset of items to have an effect.
    ## @param parent       Qt parent object.
    ## @param max_selected Upper bound on simultaneously selected items, None for unbounded.
    ## Pre-selection beyond it is cut off in list order; a selection beyond it is undone.
    def __init__(self, title: str, label: str, items: list[str], selected: list[str], parent=None,
                 max_selected: int | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._max_selected = max_selected

        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for item in items:
            list_item = QListWidgetItem(item)
            self._list.addItem(list_item)
            if item in selected and not self._limit_reached():
                list_item.setSelected(True)
        self._accepted = set(self.get_selected())  ##< Last selection within the limit —
        ## lets _enforce_limit() tell which items were just added.
        self._list.itemSelectionChanged.connect(self._enforce_limit)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addWidget(QLabel(label if max_selected is None else f"{label} (max. {max_selected})"))
        layout.addWidget(self._list)
        layout.addWidget(buttons)
        self.setLayout(layout)




    ## @brief Return the currently checked items, in list order (not selection order).
    def get_selected(self) -> list[str]:
        items = (self._list.item(i) for i in range(self._list.count()))
        return [item.text() for item in items if item.isSelected()]




    ## @brief True once max_selected items are selected.
    def _limit_reached(self) -> bool:
        return self._max_selected is not None and len(self._list.selectedItems()) >= self._max_selected


    ## @brief Undo the items just selected if they push the selection past max_selected.
    def _enforce_limit(self):
        selected = self._list.selectedItems()
        if self._max_selected is not None and len(selected) > self._max_selected:
            self._list.blockSignals(True)
            for item in selected:
                if item.text() not in self._accepted:
                    item.setSelected(False)
            self._list.blockSignals(False)
        self._accepted = set(self.get_selected())
