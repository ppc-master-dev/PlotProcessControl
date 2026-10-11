# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Per-field Y axis settings: value types and the table dialog that edits them.

from dataclasses import dataclass
from enum import Enum

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit, QComboBox, QDoubleSpinBox,
    QVBoxLayout, QMessageBox
)


## @brief How one Y axis picks its range — mutually exclusive per axis.
class AxisMode(str, Enum):
    AUTO  = "auto"   ##< pyqtgraph auto-range
    FIXED = "fixed"  ##< [y_min, y_max]
    MEAN  = "mean"   ##< [mean - delta, mean + delta], mean over the plot's visible window


_MODE_TEXT = {AxisMode.AUTO: "Auto", AxisMode.FIXED: "Fixed", AxisMode.MEAN: "Mean ± Δ"}


## @brief Y axis settings of one plotted field: label (empty = the field name), range mode and
## the parameters of every mode. Parameters of the inactive modes are kept, so switching back
## restores them.
@dataclass
class AxisSettings:
    mode: AxisMode = AxisMode.AUTO
    y_min: float = 0.0
    y_max: float = 100.0
    label: str = ""
    delta: float = 10.0


## @brief Modal table with one row per field: Label, Mode, Min/Max (Fixed) and Δ (Mean ± Δ).
## Only the inputs of a row's selected mode are enabled. OK is refused while a Fixed range has
## Min >= Max or a Mean ± Δ range has Δ <= 0 — either would collapse or invert that axis.
## @ingroup ui
class AxisDialog(QDialog):

    ## @param axes   Current settings per field, in display order.
    ## @param parent Qt parent widget.
    def __init__(self, axes: dict[str, AxisSettings], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Axes")
        self._rows: dict[str, tuple[QLineEdit, QComboBox, QDoubleSpinBox, QDoubleSpinBox,
                                    QDoubleSpinBox]] = {}

        grid = QGridLayout()
        for col, header in enumerate(("Field", "Label", "Mode", "Min", "Max", "Δ")):
            grid.addWidget(QLabel(header), 0, col)
        for row, (field, a) in enumerate(axes.items(), start=1):
            label = QLineEdit(a.label)
            label.setPlaceholderText(field)
            mode = QComboBox()
            for m, text in _MODE_TEXT.items():
                mode.addItem(text, m)
            mode.setCurrentIndex(mode.findData(a.mode))
            y_min = self._spin_box(a.y_min)
            y_max = self._spin_box(a.y_max)
            delta = self._spin_box(a.delta)
            widgets = (label, mode, y_min, y_max, delta)
            mode.currentIndexChanged.connect(lambda _, w=widgets: self._enable_for_mode(*w[1:]))
            self._enable_for_mode(mode, y_min, y_max, delta)
            for col, widget in enumerate((QLabel(field),) + widgets):
                grid.addWidget(widget, row, col)
            self._rows[field] = widgets

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(grid)
        layout.addWidget(buttons)




    ## @brief A spin box for one bound or Δ, 2 decimals, range ±1e6.
    @staticmethod
    def _spin_box(value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(-1e6, 1e6)
        spin.setDecimals(2)
        spin.setValue(value)
        return spin


    ## @brief Enable only the inputs the selected range mode uses: min/max for Fixed, Δ for Mean ± Δ.
    @staticmethod
    def _enable_for_mode(mode: QComboBox, y_min: QDoubleSpinBox, y_max: QDoubleSpinBox,
                         delta: QDoubleSpinBox):
        current = mode.currentData()
        y_min.setEnabled(current == AxisMode.FIXED)
        y_max.setEnabled(current == AxisMode.FIXED)
        delta.setEnabled(current == AxisMode.MEAN)




    ## @brief Return the edited settings per field, in the order passed in.
    ## @note AxisMode(...) is required: QComboBox hands item data of a str-Enum back as a plain
    ## str, which compares equal to the member but has no .value.
    def get_axes(self) -> dict[str, AxisSettings]:
        return {field: AxisSettings(AxisMode(mode.currentData()), y_min.value(), y_max.value(),
                                    label.text().strip(), delta.value())
                for field, (label, mode, y_min, y_max, delta) in self._rows.items()}


    ## @brief Close only if every row is valid — min < max for Fixed, Δ > 0 for Mean ± Δ;
    ## warn and stay open otherwise.
    def accept(self):
        invalid = [field for field, a in self.get_axes().items()
                   if (a.mode == AxisMode.FIXED and a.y_min >= a.y_max)
                   or (a.mode == AxisMode.MEAN and a.delta <= 0)]
        if invalid:
            QMessageBox.warning(self, "Axes",
                                "Min must be less than Max (Fixed) and Δ greater than 0 "
                                "(Mean ± Δ) for: " + ", ".join(invalid))
            return
        super().accept()
