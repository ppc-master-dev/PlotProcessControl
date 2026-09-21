# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Labeled numeric input widget with configurable bounds and live setpoint display.

from PySide6.QtCore import Qt, QEvent, QLocale, Signal
from PySide6.QtGui import QDoubleValidator, QAction
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QHBoxLayout,
    QVBoxLayout,
    QSizePolicy,
    QMenu,
    QInputDialog,
)
from ppc.contracts import FieldSample, SetPoint
from ppc.ui.atomic.field_buffer import FieldBuffer
from ppc.ui.widgets.menu_dialogs import prompt_new_name

import logging

## @brief Labeled numeric input widget with configurable bounds and live setpoint display.
## Emits valueOutput(tag, value) on Enter when the input is valid and differs from the current setpoint.
## @ingroup ui
class QtInputTemplate(QWidget):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample() for display.
    output_type  = SetPoint     ##< Produces (tag, value) via valueOutput.
    capability   = "inout"
    display_name = "Input Widget"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("input_t_set") stays internal/technical.

    valueOutput = Signal(str, float)  ##< (tag: str, value: float)
    tagChanged  = Signal(str)         ##< Emitted when the field tag is changed via the config menu.

    ## @param name    Display label shown above the input field.
    ## @param tag     Field name used to match incoming data and label outgoing signals.
    ## @param min_val Lower bound for the validator.
    ## @param max_val Upper bound for the validator.
    def __init__(self, name: str = 'No Name', tag: str | None = None,
                 min_val: float = float('-inf'), max_val: float = float('inf')):
        super().__init__()

        self._name = name
        self._min = min_val
        self._max = max_val
        self._buffer = FieldBuffer(maxlen=1)  ##< Holds only the latest setpoint — Input never
        ## needs history, so a Plot buffer with window 1 covers it (see ui/atomic/field_buffer.py).
        self._tag = tag
        self._log = logging.getLogger('ppc.input')

        # Gui-elements

        self._nameLabel = QLabel()
        self._nameLabel.setText(self._name)

        self._setpointLabel = QLabel()
        self._setpointLabel.setText(self.tr("Setpoint: No Value"))

        self._setValueLabel = QLabel()
        self._setValueLabel.setText(self.tr("Set Value") + ": ")

        self._validator = QDoubleValidator(self._min, self._max, 2)
        # Fixed locale, not QLocale::system() — sendValue() assumes comma decimal
        # separator regardless of the host OS locale (CI runners default to C/en_US).
        self._validator.setLocale(QLocale(QLocale.Language.German, QLocale.Country.Germany))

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

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("inputTemplate")
        self.setStyleSheet("QWidget#inputTemplate { border: 1px solid gray; border-radius: 4px; }")

    ## @brief Set the widget's display name.
    def setName(self, nameIn: str):
        self._name = nameIn
        self._nameLabel.setText(self._name)

    ## @brief Set the allowed input range. Also updates the validator.
    def setBoundaries(self, min_val: float, max_val: float):
        self._min = min_val
        self._max = max_val
        self._validator.setRange(self._min, self._max, 2)

    ## @brief Update the displayed current setpoint value.
    def setValue(self, now: float):
        self._buffer.append(now)
        self._setpointLabel.setText(self.tr("Setpoint") + f": {now:.2f}")

    ## @brief Set the field tag used to match incoming data and label outgoing signals.
    def setTag(self, tag: str):
        self._tag = tag

    ## @brief Return the field tag this widget displays and sends under.
    ## @note For the eventual Wiring/Broker (T082): the declaration a Broker matches against
    ## the producing Filter's get_field() (incoming) and the sending Connector's subscription (outgoing).
    def get_field(self) -> str | None:
        return self._tag

    ## @brief Slot: update displayed value when the incoming field matches this widget's tag.
    ## @note timestamp is part of the Protocol's shared signature but unused here — this
    ## widget only ever displays the latest value, it keeps no history.
    def on_field_sample(self, field: str, timestamp: float, value: float):
        if field == self._tag:
            self.setValue(value)

    ## @brief Retranslates all UI strings on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self._setValueLabel.setText(self.tr("Set Value") + ": ")
        latest = self._buffer.latest()
        if latest is None:
            self._setpointLabel.setText(self.tr("Setpoint: No Value"))
        else:
            self._setpointLabel.setText(self.tr("Setpoint") + f": {latest:.2f}")

    ## @brief Return a sysadmin QMenu for runtime reconfiguration of this widget.
    ## "Set Field" changes the tag (outgoing) and emits tagChanged for Wiring re-resolve.
    def get_menu(self) -> QMenu:
        menu = QMenu(self._name)
        act_field = QAction("Set Field...", menu)
        act_name  = QAction("Set Name...",  menu)
        act_range = QAction("Set Range...", menu)
        act_field.triggered.connect(self._open_field_dialog)
        act_name.triggered.connect(self._open_name_dialog)
        act_range.triggered.connect(self._open_range_dialog)
        menu.addAction(act_field)
        menu.addAction(act_name)
        menu.addSeparator()
        menu.addAction(act_range)
        return menu

    def _open_field_dialog(self):
        text, ok = QInputDialog.getText(self, "Set Field", "Field tag:", text=self._tag or "")
        if ok and text and text != self._tag:
            self._tag = text
            self.tagChanged.emit(self._tag)

    def _open_name_dialog(self):
        text = prompt_new_name(self, self._name, title="Set Name", label="Display name:")
        if text:
            self.setName(text)

    def _open_range_dialog(self):
        min_val, ok = QInputDialog.getDouble(self, "Set Range", "Min:", self._min, -1e6, 1e6, 2)
        if not ok:
            return
        max_val, ok = QInputDialog.getDouble(self, "Set Range", "Max:", self._max, -1e6, 1e6, 2)
        if ok:
            self.setBoundaries(min_val, max_val)

    ## @brief Slot: validate and emit the entered value on Return press.
    ## Silently drops input that fails validation or matches the current setpoint.
    def sendValue(self):
        if not self._edit.hasAcceptableInput():
            self._log.warning("Invalid input rejected for tag '%s': %s", self._tag, self._edit.text())
            return
        # Parse via the validator's own locale instead of a hardcoded comma->dot
        # replace — keeps validation and parsing on a single source of truth.
        value, ok = self._validator.locale().toDouble(self._edit.text())
        if not ok:
            self._log.warning("Locale parse failed for tag '%s': %s", self._tag, self._edit.text())
            return
        if value != self._buffer.latest():
            self._log.debug("Value sent: %s = %s", self._tag, value)
            self.valueOutput.emit(self._tag, value)