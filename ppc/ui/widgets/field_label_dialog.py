# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Modal table for giving fields display labels.

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit, QVBoxLayout


## @brief One row per field: the field name and an editable display label, with the field name
## as placeholder — an empty label means "show the field name".
## @ingroup ui
class FieldLabelDialog(QDialog):

    ## @param labels Current label per field, in display order ("" = none set).
    ## @param parent Qt parent widget.
    def __init__(self, labels: dict[str, str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Labels")
        self._edits: dict[str, QLineEdit] = {}

        grid = QGridLayout()
        grid.addWidget(QLabel("Field"), 0, 0)
        grid.addWidget(QLabel("Label"), 0, 1)
        for row, (field, label) in enumerate(labels.items(), start=1):
            edit = QLineEdit(label)
            edit.setPlaceholderText(field)
            grid.addWidget(QLabel(field), row, 0)
            grid.addWidget(edit, row, 1)
            self._edits[field] = edit

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(grid)
        layout.addWidget(buttons)


    ## @brief Return the edited label per field, stripped, in the order passed in.
    def get_labels(self) -> dict[str, str]:
        return {field: edit.text().strip() for field, edit in self._edits.items()}
