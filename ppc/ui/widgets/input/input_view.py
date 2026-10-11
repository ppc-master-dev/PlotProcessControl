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


## @brief QDoubleValidator on the C locale that also takes "," as the decimal separator and
## never accepts digit grouping — "93,5" and "93.5" both mean 93.5, shown as "93.5" like the
## setpoint label, the plot axes and the line protocol payload.
## @note Without RejectGroupSeparator a grouping locale reads a separator as thousands — the
## German one turned "6.100" into 6100, a value a thousand times too large, sent silently.
## "1,000" is read as 1.0: any choice is wrong for someone, this one never grows a value.
class DecimalValidator(QDoubleValidator):

    ## @brief C locale without digit grouping; "," is mapped to "." in validate().
    def __init__(self, parent=None):
        super().__init__(parent)
        locale = QLocale.c()
        locale.setNumberOptions(QLocale.NumberOption.RejectGroupSeparator)
        self.setLocale(locale)

    ## @brief Rewrite "," to "." before validating, so the line edit shows the dot too.
    def validate(self, text: str, pos: int):
        return super().validate(text.replace(',', '.'), pos)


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

        self._name_label = QLabel()
        self._name_label.setText(name)

        self._setpoint_label = QLabel()
        self._setpoint_label.setText(self.tr("Setpoint: No Value"))

        self._set_value_label = QLabel()
        self._set_value_label.setText(self.tr("Set Value") + ": ")

        # Fixed locale, not QLocale::system() — parse_current_text() assumes a dot decimal
        # separator regardless of the host OS locale.
        self._validator = DecimalValidator()

        self._edit = QLineEdit()
        self._edit.setValidator(self._validator)
        self._edit.returnPressed.connect(self.submitted.emit)

        layout = QVBoxLayout()
        layout.addWidget(self._name_label)
        layout.addWidget(self._setpoint_label)

        setpoint_layout = QHBoxLayout()
        setpoint_layout.addWidget(self._set_value_label)
        setpoint_layout.addWidget(self._edit)
        layout.addLayout(setpoint_layout)

        self.setLayout(layout)

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("inputTemplate")
        self.setStyleSheet("QWidget#inputTemplate { border: 1px solid gray; border-radius: 4px; }")




    ## @brief Update the displayed name label.
    def set_name(self, name: str):
        self._name_label.setText(name)

    ## @brief Reconfigure the validator's accepted range.
    def set_range(self, min_val: float, max_val: float):
        self._validator.setRange(min_val, max_val, 2)


    ## @brief Display a setpoint value, or "No Value" if None.
    def show_setpoint(self, value: float | None):
        self._current_value = value
        if value is None:
            self._setpoint_label.setText(self.tr("Setpoint: No Value"))
        else:
            self._setpoint_label.setText(self.tr("Setpoint") + f": {value:.2f}")




    ## @brief Current raw text in the line edit.
    def text(self) -> str:
        return self._edit.text()

    ## @brief Empty the line edit, e.g. after a value was submitted.
    def clear_text(self):
        self._edit.clear()

    ## @brief Whether the current text satisfies the validator.
    def has_acceptable_input(self) -> bool:
        return self._edit.hasAcceptableInput()

    ## @brief Parse the current text via the validator's own locale (dot decimal separator).
    ## @return (value, ok) — mirrors QLocale.toDouble()'s own return shape.
    def parse_current_text(self) -> tuple[float, bool]:
        return self._validator.locale().toDouble(self._edit.text())




    ## @brief Retranslates all UI strings on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    ## @brief Re-apply translated label texts.
    def _retranslate(self):
        self._set_value_label.setText(self.tr("Set Value") + ": ")
        self.show_setpoint(self._current_value)
