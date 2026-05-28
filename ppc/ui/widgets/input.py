# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Labeled numeric input widget with configurable bounds and live setpoint display.

from PySide6.QtCore import Qt, QEvent, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QHBoxLayout,
    QVBoxLayout,
    QSizePolicy
)

import logging

## @brief Labeled numeric input widget with configurable bounds and live setpoint display.
## Emits valueOutput(tag, value) on Enter when the input is valid and differs from the current setpoint.
class InputTemplate(QWidget):

    valueOutput = Signal(str, float)  ##< (tag: str, value: float)

    def __init__(self):
        super().__init__()

        self._name = 'No Name'
        self._Min = float('-inf')
        self._Max = float('inf')
        self._nowValue = None
        self._out = None
        self._tag = None
        self._log = logging.getLogger('ppc.input')

        # Gui-elements

        self._nameLabel = QLabel()
        self._nameLabel.setText(self._name)

        self._setpointLabel = QLabel()
        self._setpointLabel.setText(self.tr("Setpoint: No Value"))

        self._setValueLabel = QLabel()
        self._setValueLabel.setText(self.tr("Set Value") + ": ")

        self._validator = QDoubleValidator(self._Min, self._Max, 2)

        self._edit = QLineEdit()
        self._edit.setValidator(self._validator)

        # Gui Layout

        layout = QVBoxLayout()

        layout.addWidget(self._nameLabel)
        layout.addWidget(self._setpointLabel)

        setpoint_layout = QHBoxLayout()
        setpoint_layout.addWidget(self._setValueLabel)
        setpoint_layout.addWidget(self._edit)
        layout.addLayout(setpoint_layout)

        self.setLayout(layout)

        # Signals

        self._edit.returnPressed.connect(self.sendValue)

        # add some Style

        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("inputTemplate")
        self.setStyleSheet("QWidget#inputTemplate { border: 1px solid gray; border-radius: 4px; }")

    ## @brief Set the widget's display name.
    def setName(self, nameIn: str):
        self._name = nameIn
        self._nameLabel.setText(self._name)

    ## @brief Set the allowed input range. Also updates the validator.
    def setBoundaries(self, min: float, max: float):
        self._Min = min
        self._Max = max
        self._validator.setRange(self._Min, self._Max, 2)

    ## @brief Update the displayed current setpoint value.
    def setValue(self, now: float):
        self._nowValue = now
        self._setpointLabel.setText(self.tr("Setpoint") + f": {self._nowValue:.2f}")

    ## @brief Set the field tag used to match incoming data and label outgoing signals.
    def setTag(self, tag: str):
        self._tag = tag

    ## @brief Slot: update displayed value when the incoming tag matches this widget's tag.
    def onFieldReceived(self, tag:str, value: float):
        if tag == self._tag:
            self.setValue(value)

    ## @brief Retranslates all UI strings on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self._setValueLabel.setText(self.tr("Set Value") + ": ")
        if self._nowValue is None:
            self._setpointLabel.setText(self.tr("Setpoint: No Value"))
        else:
            self._setpointLabel.setText(self.tr("Setpoint") + f": {self._nowValue:.2f}")

    ## @brief Slot: validate and emit the entered value on Return press.
    ## Silently drops input that fails validation or matches the current setpoint.
    def sendValue(self):
        if not self._edit.hasAcceptableInput():
            self._log.warning("Invalid input rejected for tag '%s': %s", self._tag, self._edit.text())
            return
        value = float(self._edit.text().replace(',', '.'))
        if value != self._nowValue:
            self._out = value
            self._log.debug("Value sent: %s = %s", self._tag, self._out)
            self.valueOutput.emit(self._tag, self._out)