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
## @note Two tags, deliberately separate: "tag" is what a setpoint is sent under, "feedback_tag"
## is the field the device writes the accepted setpoint back on — the displayed "Setpoint" is
## only ever that confirmed value, never the one just sent. Both usually carry the same name,
## hence feedback_tag defaulting to tag, but a device is free to report back under another.
## @ingroup ui
class QtInputTemplate(QWidget, UiElement):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample() for display.
    output_type  = SetPoint     ##< Produces (tag, value) via valueOutput.
    display_name = "Input Widget"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("input_t_set") stays internal/technical.

    valueOutput = Signal(str, float)  ##< (tag: str, value: float)
    subscriptionChanged = Signal(list)  ##< [feedback_tag] — emitted when the feedback tag is
    ## changed via the config menu; same signal QtPlotTemplate/QtDisplayBoard use, so
    ## ModuleManager re-wires all three the same way.
    configChanged = Signal()  ##< Emitted after name/tag/range change via the menu — ModuleManager
    ## reacts the same generic getattr() way, saving every UI element's settings, same
    ## "just persist everything" approach Processor's configChanged already uses.

    ## @param name    Display label shown above the input field.
    ## @param tag          Tag outgoing setpoints are sent under.
    ## @param feedback_tag Field the confirmed setpoint arrives on; None means same as tag.
    ## @param min_val      Lower bound for the validator.
    ## @param max_val      Upper bound for the validator.
    def __init__(self, name: str = 'No Name', tag: str | None = None,
                 feedback_tag: str | None = None,
                 min_val: float = float('-inf'), max_val: float = float('inf')):
        super().__init__()

        self._name = name
        self._min = min_val
        self._max = max_val
        self._buffer = FieldBuffer(maxlen=1)  ##< Holds only the latest setpoint — Input never
        ## needs history, so a Plot buffer with window 1 covers it (see ui/atomic/field_buffer.py).
        self._tag = tag
        self._feedback_tag = feedback_tag or tag
        self._wiring = None  ##< Set by ModuleManager via set_wiring(); source of the feedback
        ## dialog's field list, same as QtPlotTemplate's subscribe dialog.
        self._log = logging.getLogger('ppc.input')

        self._view = InputView(name)
        self._view.set_range(min_val, max_val)
        self._view.submitted.connect(self.send_value)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)
        self.setLayout(layout)




    # ── Setters ───────────────────────────────────────────────────────────────

    ## @brief Set the widget's display name.
    def set_name(self, name: str):
        self._name = name
        self._view.set_name(name)

    ## @brief Set the allowed input range. Also updates the validator.
    def set_boundaries(self, min_val: float, max_val: float):
        self._min = min_val
        self._max = max_val
        self._view.set_range(min_val, max_val)

    ## @brief Update the displayed current setpoint value.
    def set_value(self, value: float):
        self._buffer.append(value)
        self._view.show_setpoint(value)

    ## @brief Set the tag outgoing setpoints are sent under.
    def set_send_tag(self, tag: str):
        self._tag = tag




    # ── Fields and wiring ─────────────────────────────────────────────────────

    ## @brief Return the tag outgoing setpoints are sent under.
    def get_send_tag(self) -> str | None:
        return self._tag

    ## @brief Return the field this widget displays — the feedback tag. UiElementManager falls
    ## back to [get_field()] as this element's subscription when nothing else declares one.
    def get_field(self) -> str | None:
        return self._feedback_tag

    ## @brief Receive the Wiring reference — called by ModuleManager, same as QtPlotTemplate.
    def set_wiring(self, wiring):
        self._wiring = wiring




    # ── Incoming samples ──────────────────────────────────────────────────────

    ## @brief Slot: update displayed value when the incoming field matches the feedback tag.
    ## @note timestamp is part of the Protocol's shared signature but unused here — this
    ## widget only ever displays the latest value, it keeps no history.
    def on_field_sample(self, field: str, timestamp: float, value: float):
        if field == self._feedback_tag:
            self.set_value(value)




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return a sysadmin QMenu for runtime reconfiguration of this widget.
    def get_menu(self) -> QMenu:
        menu = QMenu(self._name)
        act_send     = QAction(self.tr("Set Send Tag..."),     menu)
        act_feedback = QAction(self.tr("Set Feedback Tag..."), menu)
        act_name     = QAction(self.tr("Set Name..."),         menu)
        act_range    = QAction(self.tr("Set Range..."),        menu)
        act_send.triggered.connect(self._open_send_tag_dialog)
        act_feedback.triggered.connect(self._open_feedback_dialog)
        act_name.triggered.connect(self._open_name_dialog)
        act_range.triggered.connect(self._open_range_dialog)
        menu.addAction(act_send)
        menu.addAction(act_feedback)
        menu.addAction(act_name)
        menu.addSeparator()
        menu.addAction(act_range)
        return menu


    ## @brief Free text — nothing in the app knows which tags a device accepts.
    def _open_send_tag_dialog(self):
        text, ok = QInputDialog.getText(self, "Set Send Tag", "Send tag:", text=self._tag or "")
        if ok and text and text != self._tag:
            self._tag = text
            self.configChanged.emit()


    ## @brief Pick from the fields active Filters produce, plus the current one. Editable, since
    ## the Filter for a feedback tag may not exist yet — the widget just stays unwired until it does.
    def _open_feedback_dialog(self):
        available = (self._wiring.get_available_filter_fields(self.accepted_samples)
                     if self._wiring is not None else [])
        items = sorted(set(available) | ({self._feedback_tag} if self._feedback_tag else set()))
        current = items.index(self._feedback_tag) if self._feedback_tag in items else 0
        text, ok = QInputDialog.getItem(self, "Set Feedback Tag", "Feedback tag:",
                                        items, current, True)
        if ok and text and text != self._feedback_tag:
            self._feedback_tag = text
            self.subscriptionChanged.emit([text])
            self.configChanged.emit()


    ## @brief Prompt for a new display name.
    def _open_name_dialog(self):
        text = prompt_new_name(self, self._name, title="Set Name", label="Display name:")
        if text:
            self.set_name(text)
            self.configChanged.emit()


    ## @brief Prompt for min and max of the accepted setpoint range.
    def _open_range_dialog(self):
        min_val, ok = QInputDialog.getDouble(self, "Set Range", "Min:", self._min, -1e6, 1e6, 2)
        if not ok:
            return
        max_val, ok = QInputDialog.getDouble(self, "Set Range", "Max:", self._max, -1e6, 1e6, 2)
        if ok:
            self.set_boundaries(min_val, max_val)
            self.configChanged.emit()




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Read name/tags/range from this input's QSettings group and apply them.
    def load_settings(self, s) -> None:
        self.set_name(str(s.value(f"{self.settings_group}/name", self._name)))
        tag = s.value(f"{self.settings_group}/tag", self._tag)
        self._tag = str(tag) if tag is not None else None
        feedback = s.value(f"{self.settings_group}/feedback_tag", self._feedback_tag)
        self._feedback_tag = str(feedback) if feedback is not None else None
        min_val = float(str(s.value(f"{self.settings_group}/min_val", self._min)))
        max_val = float(str(s.value(f"{self.settings_group}/max_val", self._max)))
        self.set_boundaries(min_val, max_val)


    ## @brief Write current name/tags/range to this input's QSettings group.
    def save_settings(self, s) -> None:
        s.setValue(f"{self.settings_group}/name", self._name)
        s.setValue(f"{self.settings_group}/tag", self._tag or "")
        s.setValue(f"{self.settings_group}/feedback_tag", self._feedback_tag or "")
        s.setValue(f"{self.settings_group}/min_val", self._min)
        s.setValue(f"{self.settings_group}/max_val", self._max)




    # ── Sending ───────────────────────────────────────────────────────────────

    ## @brief Slot: validate and emit the entered value on Return press.
    ## Silently drops input that fails validation or matches the current setpoint. Valid input
    ## is cleared either way — the confirmed value shows in the setpoint label, not here;
    ## invalid input stays so it can be corrected. Without a send tag nothing is sent — a fresh
    ## install has none preset, and an untagged setpoint has no device field to land on.
    def send_value(self):
        if not self._tag:
            self._log.warning("No send tag set — value not sent: %s", self._view.text())
            return
        if not self._view.has_acceptable_input():
            self._log.warning("Invalid input rejected for tag '%s': %s", self._tag, self._view.text())
            return
        value, ok = self._view.parse_current_text()
        if not ok:
            self._log.warning("Locale parse failed for tag '%s': %s", self._tag, self._view.text())
            return
        self._view.clear_text()
        if value != self._buffer.latest():
            self._log.debug("Value sent: %s = %s", self._tag, value)
            self.valueOutput.emit(self._tag, value)
