# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Read-only multi-field scoreboard widget — latest value per field, no history.

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget, QLabel, QGridLayout, QMenu
from ppc.contracts import FieldSample
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.menu_dialogs import prompt_new_name
from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog
from ppc.ui.widgets.field_label_dialog import FieldLabelDialog

MAX_FIELDS = 50  ##< Subscribe dialog cap — well above any real board, keeps the grid readable.

## @brief Displays the latest value of an arbitrary set of fields as a read-only label grid.
## Fields are not configured at construction time — a row is allocated lazily on first
## on_field_sample() for a given field, mirroring QtPlotTemplate's lazy curve allocation
## (T088). Keeps no history and produces no output; counterpart to QtPlotTemplate (keeps
## a time series, one field per curve) and QtInputTemplate (single field, no display grid).
## Demonstrates that "shows multiple fields" and "keeps a time series" are independent axes
## (T104) — this widget has the first without the second.
## @ingroup ui
class QtDisplayBoard(QWidget, UiElement):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample().
    output_type  = None         ##< Pure display sink — no output signal.
    display_name = "Display Board"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("display_board") stays internal/technical.

    subscriptionChanged = Signal(list)  ##< Emitted with the new field list when changed via
    ## the "Subscribe to..." dialog — ModuleManager reacts by updating UiElementManager's
    ## subscription table, persisting it, and re-resolving Wiring.
    configChanged = Signal()  ##< Emitted after a rename or label change via the menu — ModuleManager reacts
    ## the same generic getattr() way, saving every UI element's settings.

    ## @param name Widget display name — shown as menu title, user-renameable at runtime.
    def __init__(self, name: str = "DisplayBoard"):
        super().__init__()
        self._name = name
        self._value_labels: dict[str, QLabel] = {}
        self._name_labels: dict[str, QLabel] = {}  ##< Left column per row — kept to relabel.
        self._labels: dict[str, str] = {}  ##< Display label per field, kept across
        ## re-subscribes; a field without one shows its own name.
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Subscribe to..."
        ## a live list of fields active Filters produce. None until then (e.g. in tests), in
        ## which case the dialog offers only fields already displayed.

        self._grid = QGridLayout()
        self.setLayout(self._grid)

        ## @note Same ID-selector pattern as QtInputTemplate: WA_StyledBackground + objectName
        ## scopes the border to this widget only, not its child QLabels (a bare setStyleSheet()
        ## on the widget would otherwise cascade the border rule to every descendant).
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("displayBoard")
        self.setStyleSheet("QWidget#displayBoard { border: 1px solid gray; border-radius: 4px; }")

    ## @brief Update a field's displayed value, allocating a new row on first encounter.
    ## @param field     Field name — row is created lazily if not yet seen.
    ## @param timestamp Unix timestamp in seconds — unused, this widget keeps no history.
    ## @param value     Numeric value to display.
    def on_field_sample(self, field: str, timestamp: float, value: float):
        if field not in self._value_labels:
            self._allocate_row(field)
        self._value_labels[field].setText(f"{value:.2f}")

    ## @brief Return the fields currently displayed (grows as new fields arrive).
    def get_fields(self) -> list[str]:
        return list(self._value_labels.keys())

    ## @brief Give this board a reference to Wiring, for "Subscribe to..." to offer the fields
    ## active Filters produce — same setter pattern as QtPlotTemplate.set_wiring().
    def set_wiring(self, wiring):
        self._wiring = wiring

    def _allocate_row(self, field: str):
        row = len(self._value_labels)
        name_label = QLabel(f"{self._labels.get(field) or field}:")
        self._grid.addWidget(name_label, row, 0)
        self._name_labels[field] = name_label
        value_label = QLabel("—")
        self._grid.addWidget(value_label, row, 1)
        self._value_labels[field] = value_label

    ## @brief Return a fresh "Rename.../Subscribe to.../Labels..." QMenu reflecting current state.
    ## Rebuilt on every call, not cached — see QtPlotTemplate.get_menu() for the rationale.
    def get_menu(self) -> QMenu:
        return self._build_menu()

    def _build_menu(self) -> QMenu:
        menu = QMenu(self._name, self)
        act_rename = QAction("Rename...", menu)
        act_rename.triggered.connect(self._open_rename_dialog)
        act_subscribe = QAction("Subscribe to...", menu)
        act_subscribe.triggered.connect(self._open_subscribe_dialog)
        act_labels = QAction("Labels...", menu)
        act_labels.triggered.connect(self._open_label_dialog)
        menu.addAction(act_rename)
        menu.addAction(act_subscribe)
        menu.addAction(act_labels)
        return menu

    ## @brief Edit the display label of every displayed field in one table.
    ## @note Offers the fields currently displayed, not the subscription — same reasoning as
    ## QtPlotTemplate's "Axes..." dialog: a row only exists once its first sample arrived.
    def _open_label_dialog(self):
        fields = self.get_fields()
        if not fields:
            return
        dialog = FieldLabelDialog({f: self._labels.get(f, "") for f in fields}, parent=self)
        if not dialog.exec():
            return
        for field, label in dialog.get_labels().items():
            if label:
                self._labels[field] = label
            else:
                self._labels.pop(field, None)
            self._name_labels[field].setText(f"{label or field}:")
        self.configChanged.emit()

    def _open_rename_dialog(self):
        text = prompt_new_name(self, self._name)
        if text:
            self._name = text
            self.configChanged.emit()

    ## @brief Read the display name and per-field labels from this board's QSettings group.
    def load_settings(self, s) -> None:
        g = self.settings_group
        self._name = str(s.value(f"{g}/name", self._name))
        s.beginGroup(f"{g}/labels")
        fields = s.childKeys()
        s.endGroup()
        self._labels = {field: str(s.value(f"{g}/labels/{field}")) for field in fields}

    ## @brief Write the current display name and per-field labels to this board's QSettings group.
    def save_settings(self, s) -> None:
        g = self.settings_group
        s.setValue(f"{g}/name", self._name)
        s.remove(f"{g}/labels")
        for field, label in self._labels.items():
            s.setValue(f"{g}/labels/{field}", label)

    ## @brief Prompt for the set of fields to display, from a checklist of fields active Filters
    ## produce plus whatever is already displayed — same selection source as QtPlotTemplate's
    ## dialog. Only Filter outputs reach this board, so a free-text field without a Filter
    ## behind it could never show up; the checklist makes that visible up front.
    ## @note Pre-selects from get_fields() — the fields that have actually delivered a sample
    ## so far, not the true configured subscription (this widget doesn't own that state; it
    ## lives in UiElementManager). Can under-represent a freshly subscribed field that hasn't
    ## fired yet.
    def _open_subscribe_dialog(self):
        current = self.get_fields()
        available = self._wiring.get_available_filter_fields() if self._wiring is not None else []
        items = sorted(set(available) | set(current))
        if not items:
            return
        dialog = MultiSelectDialog("Subscribe", "Fields:", items, current, parent=self,
                                   max_selected=MAX_FIELDS)
        if not dialog.exec():
            return
        self._clear_display()
        self.subscriptionChanged.emit(dialog.get_selected())

    ## @brief Remove every row from the grid and forget every field seen so far.
    ## @note Rows are only ever added lazily by _allocate_row(), never removed — without this,
    ## a field dropped from the subscription would sit frozen at its last value forever,
    ## looking like the reconfigure had no effect. Rows for the newly subscribed fields are
    ## re-allocated the normal lazy way, on their next on_field_sample().
    def _clear_display(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        self._value_labels.clear()
        self._name_labels.clear()
