# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Pure-rendering half of the Input widget — layout, labels, line edit and validator.
## No buffering, no menu, no business logic; see input_controller.py for that.

from PySide6.QtCore import Qt, QEvent, QLocale, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QHBoxLayout,
    QVBoxLayout,
    QSizePolicy,
)

## @brief Labeled numeric input field with a live setpoint display. Owns every Qt widget
## involved in rendering; exposes intention-revealing accessors (text(), has_acceptable_input(),
## parse_current_text()) instead of the raw QLineEdit/QDoubleValidator, so QtInputTemplate never
## has to reach past this class into Qt widget internals.
## @ingroup ui
class InputView(QWidget):

    submitted = Signal()  ##< Emitted when Enter is pressed in the line edit. The controller
    ## decides what "submitted" means (validate, compare, emit) — this view has no opinion.

    ## @param name Display label shown above the input field.
    def __init__(self, name: str = 'No Name'):
        super().__init__()
        self._current_value: float | None = None  ##< Last value passed to show_setpoint() —
        ## kept only to redraw the label correctly on a runtime language change.

        self._nameLabel = QLabel()
        self._nameLabel.setText(name)

        self._setpointLabel = QLabel()
        self._setpointLabel.setText(self.tr("Setpoint: No Value"))

        self._setValueLabel = QLabel()
        self._setValueLabel.setText(self.tr("Set Value") + ": ")

        self._validator = QDoubleValidator()
        # Fixed locale, not QLocale::system() — parse_current_text() assumes comma decimal
        # separator regardless of the host OS locale (CI runners default to C/en_US).
        self._validator.setLocale(QLocale(QLocale.Language.German, QLocale.Country.Germany))

        self._edit = QLineEdit()
        self._edit.setValidator(self._validator)
        self._edit.returnPressed.connect(self.submitted.emit)

        layout = QVBoxLayout()
        layout.addWidget(self._nameLabel)
        layout.addWidget(self._setpointLabel)

        setpoint_layout = QHBoxLayout()
        setpoint_layout.addWidget(self._setValueLabel)
        setpoint_layout.addWidget(self._edit)
        layout.addLayout(setpoint_layout)

        self.setLayout(layout)

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("inputTemplate")
        self.setStyleSheet("QWidget#inputTemplate { border: 1px solid gray; border-radius: 4px; }")

    ## @brief Update the displayed name label.
    def set_name(self, name: str):
        self._nameLabel.setText(name)

    ## @brief Reconfigure the validator's accepted range.
    def set_range(self, min_val: float, max_val: float):
        self._validator.setRange(min_val, max_val, 2)

    ## @brief Display a setpoint value, or "No Value" if None.
    def show_setpoint(self, value: float | None):
        self._current_value = value
        if value is None:
            self._setpointLabel.setText(self.tr("Setpoint: No Value"))
        else:
            self._setpointLabel.setText(self.tr("Setpoint") + f": {value:.2f}")

    ## @brief Current raw text in the line edit.
    def text(self) -> str:
        return self._edit.text()

    ## @brief Empty the line edit, e.g. after a value was submitted.
    def clear_text(self):
        self._edit.clear()

    ## @brief Whether the current text satisfies the validator.
    def has_acceptable_input(self) -> bool:
        return self._edit.hasAcceptableInput()

    ## @brief Parse the current text via the validator's own locale (comma decimal separator).
    ## @return (value, ok) — mirrors QLocale.toDouble()'s own return shape.
    def parse_current_text(self) -> tuple[float, bool]:
        return self._validator.locale().toDouble(self._edit.text())

    ## @brief Retranslates all UI strings on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self._setValueLabel.setText(self.tr("Set Value") + ": ")
        self.show_setpoint(self._current_value)
