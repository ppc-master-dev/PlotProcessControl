# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Controller half of the Input widget — buffering, menu/dialogs, signals. Composes
## InputView for all rendering; see input_view.py.

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMenu, QInputDialog
from ppc.contracts import FieldSample, SetPoint
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.atomic.field_buffer import FieldBuffer
from ppc.ui.widgets.input.input_view import InputView
from ppc.ui.widgets.menu_dialogs import prompt_new_name

import logging

## @brief Labeled numeric input widget with configurable bounds and live setpoint display.
## Emits valueOutput(tag, value) on Enter when the input is valid and differs from the current setpoint.
## @ingroup ui
class QtInputTemplate(QWidget, UiElement):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample() for display.
    output_type  = SetPoint     ##< Produces (tag, value) via valueOutput.
    capability   = "inout"
    display_name = "Input Widget"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("input_t_set") stays internal/technical.

    valueOutput = Signal(str, float)  ##< (tag: str, value: float)
    tagChanged  = Signal(str)         ##< Emitted when the field tag is changed via the config menu.
    configChanged = Signal()  ##< Emitted after name/tag/range change via the menu — ModuleManager
    ## reacts the same generic getattr() way, saving every UI element's settings, same
    ## "just persist everything" approach Processor's configChanged already uses.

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

        self._view = InputView(name)
        self._view.set_range(min_val, max_val)
        self._view.submitted.connect(self.sendValue)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)
        self.setLayout(layout)

    ## @brief Set the widget's display name.
    def setName(self, nameIn: str):
        self._name = nameIn
        self._view.set_name(nameIn)

    ## @brief Set the allowed input range. Also updates the validator.
    def setBoundaries(self, min_val: float, max_val: float):
        self._min = min_val
        self._max = max_val
        self._view.set_range(min_val, max_val)

    ## @brief Update the displayed current setpoint value.
    def setValue(self, now: float):
        self._buffer.append(now)
        self._view.show_setpoint(now)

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
            self.configChanged.emit()

    def _open_name_dialog(self):
        text = prompt_new_name(self, self._name, title="Set Name", label="Display name:")
        if text:
            self.setName(text)
            self.configChanged.emit()

    def _open_range_dialog(self):
        min_val, ok = QInputDialog.getDouble(self, "Set Range", "Min:", self._min, -1e6, 1e6, 2)
        if not ok:
            return
        max_val, ok = QInputDialog.getDouble(self, "Set Range", "Max:", self._max, -1e6, 1e6, 2)
        if ok:
            self.setBoundaries(min_val, max_val)
            self.configChanged.emit()

    ## @brief Read name/tag/range from this input's QSettings group and apply them.
    def load_settings(self, s) -> None:
        self.setName(str(s.value(f"{self.settings_group}/name", self._name)))
        tag = s.value(f"{self.settings_group}/tag", self._tag)
        self._tag = str(tag) if tag is not None else None
        min_val = float(str(s.value(f"{self.settings_group}/min_val", self._min)))
        max_val = float(str(s.value(f"{self.settings_group}/max_val", self._max)))
        self.setBoundaries(min_val, max_val)

    ## @brief Write current name/tag/range to this input's QSettings group.
    def save_settings(self, s) -> None:
        s.setValue(f"{self.settings_group}/name", self._name)
        s.setValue(f"{self.settings_group}/tag", self._tag or "")
        s.setValue(f"{self.settings_group}/min_val", self._min)
        s.setValue(f"{self.settings_group}/max_val", self._max)

    ## @brief Slot: validate and emit the entered value on Return press.
    ## Silently drops input that fails validation or matches the current setpoint.
    def sendValue(self):
        if not self._view.has_acceptable_input():
            self._log.warning("Invalid input rejected for tag '%s': %s", self._tag, self._view.text())
            return
        value, ok = self._view.parse_current_text()
        if not ok:
            self._log.warning("Locale parse failed for tag '%s': %s", self._tag, self._view.text())
            return
        if value != self._buffer.latest():
            self._log.debug("Value sent: %s = %s", self._tag, value)
            self.valueOutput.emit(self._tag, value)
