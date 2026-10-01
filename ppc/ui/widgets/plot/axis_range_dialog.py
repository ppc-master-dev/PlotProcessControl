# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Per-field Y axis range: value type and the table dialog that edits it.

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QLabel, QCheckBox, QDoubleSpinBox, QVBoxLayout,
    QMessageBox
)


## @brief Y axis range of one plotted field — auto-ranged, or fixed to [y_min, y_max].
## y_min/y_max are kept while auto is on, so switching back to fixed restores the last range.
@dataclass
class AxisRange:
    auto: bool = True
    y_min: float = 0.0
    y_max: float = 100.0


## @brief Modal table with one row per field: Auto checkbox plus Min/Max spin boxes, the latter
## disabled while Auto is checked. OK is refused while any fixed range has Min >= Max — it
## would collapse or invert that axis.
## @ingroup ui
class AxisRangeDialog(QDialog):

    ## @param ranges Current range per field, in display order.
    ## @param parent Qt parent widget.
    def __init__(self, ranges: dict[str, AxisRange], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Y Range")
        self._rows: dict[str, tuple[QCheckBox, QDoubleSpinBox, QDoubleSpinBox]] = {}

        grid = QGridLayout()
        for col, header in enumerate(("Field", "Auto", "Min", "Max")):
            grid.addWidget(QLabel(header), 0, col)
        for row, (field, r) in enumerate(ranges.items(), start=1):
            auto = QCheckBox()
            auto.setChecked(r.auto)
            y_min = self._spin_box(r.y_min)
            y_max = self._spin_box(r.y_max)
            for spin in (y_min, y_max):
                spin.setEnabled(not r.auto)
                auto.toggled.connect(lambda checked, sb=spin: sb.setEnabled(not checked))
            grid.addWidget(QLabel(field), row, 0)
            grid.addWidget(auto, row, 1)
            grid.addWidget(y_min, row, 2)
            grid.addWidget(y_max, row, 3)
            self._rows[field] = (auto, y_min, y_max)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(grid)
        layout.addWidget(buttons)

    @staticmethod
    def _spin_box(value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(-1e6, 1e6)
        spin.setDecimals(2)
        spin.setValue(value)
        return spin

    ## @brief Return the edited range per field, in the order passed in.
    def get_ranges(self) -> dict[str, AxisRange]:
        return {field: AxisRange(auto.isChecked(), y_min.value(), y_max.value())
                for field, (auto, y_min, y_max) in self._rows.items()}

    def accept(self):
        invalid = [field for field, r in self.get_ranges().items()
                   if not r.auto and r.y_min >= r.y_max]
        if invalid:
            QMessageBox.warning(self, "Y Range",
                                "Min must be less than Max for: " + ", ".join(invalid))
            return
        super().accept()
