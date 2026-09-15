# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt data filter: extracts and range-validates a single numeric field from parsed data dicts.

from PySide6.QtCore import QObject, Signal, QSettings
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction
from ppc.processors.atomic.signal_filter import SignalFilter
from ppc.processors.abc.processor import Processor
from ppc.contracts import ContractDict, ContractPayload, FieldSample
import logging

## @brief Qt filter: extracts one numeric field from a parsed data dict, gates it by range,
## and conditions it through a SignalFilter (outlier rejection + moving average).
## Emits filterOutput(field, timestamp, value) when the value passes all checks.
## The internal SignalFilter's window size and outlier threshold are bootstrapped via the
## `window`/`max_delta` constructor parameters and adjustable live via "Set Window..."/
## "Set Outlier Threshold...". Menu title is "<name> (<field>)" — "Set Name..." distinguishes
## multiple Filter instances (T123) beyond just their field, e.g. two filters both on
## different fields still benefit from a name more descriptive than the raw field tag.
## @ingroup processing
class QtDataFilter(QObject, Processor):

    input_type   = ContractDict  ##< Consumes parsed LP dicts via process().
    output_type  = FieldSample   ##< Produces (field, timestamp, value) via filterOutput.
    capability   = "inout"
    display_name = "Filter"      ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("data_filter") stays internal/technical.

    filterOutput = Signal(str, float, float)  ##< (field: str, timestamp: float, value: float)
    configChanged = Signal()  ##< Emitted after field/range change via the menu — ModuleManager
    ## reacts by persisting settings and re-resolving Wiring (get_field() may now return
    ## something else, so any existing connection built against the old field is stale).

    ## @param field     Field name to extract from the data dict.
    ## @param min_val   Lower bound (inclusive).
    ## @param max_val   Upper bound (inclusive).
    ## @param window    Moving average window size passed to SignalFilter.
    ## @param max_delta Outlier threshold passed to SignalFilter. None disables outlier rejection.
    ## @param parent    Qt parent object.
    def __init__(self, field: str, min_val: float, max_val: float,
                 window: int = 5, max_delta: float | None = None, parent=None):
        super().__init__(parent)
        self._name = "Filter"  ##< User-settable display name, separate from the field it
        ## tracks — distinguishes multiple Filter instances (T123) beyond just their field.
        self._field = field
        self._min_val = min_val
        self._max_val = max_val
        self._signal_filter = SignalFilter(window=window, max_delta=max_delta)
        self._log = logging.getLogger('ppc.data_filter')
        self._menu: QMenu | None = None  ##< Kept to retitle on field rename. Reassigned to a
        ## fresh QMenu on every get_menu() call — ProcessingManager._refresh_menu() calls
        ## get_menu() again on *any* processor's live add/remove, not just once at startup.
        ## Still correct: get_menu() is never called concurrently with a dialog
        ## triggered from the menu it just built (dialogs are modal), so this always points at
        ## whichever menu instance is actually open when a rename happens.
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Set Field..."
        ## a live list of fields arriving from Connectors. None until then (e.g. in tests, or
        ## before ModuleManager finishes wiring), in which case the dialog falls back to free text.

    ## @brief Return the field this filter produces via filterOutput.
    def get_field(self) -> str:
        return self._field

    ## @brief Give this filter a reference to Wiring, for "Set Field..." to offer a live
    ## selection of fields seen arriving from Connectors instead of free text.
    ## @note Setter, not a constructor param — ModuleLoader.instantiate() builds this instance
    ## from Entry Points before Wiring exists; ModuleManager calls this once, right after.
    def set_wiring(self, wiring):
        self._wiring = wiring

    ## @brief Group name this filter's settings live under — its Entry Point key (e.g.
    ## "data_filter_level"), stable across a field rename, unlike deriving it from the field
    ## itself would be. Falls back to a field-derived name for instances not created via
    ## ModuleLoader (e.g. direct construction in tests).
    @property
    def settings_group(self) -> str:
        return self._module_key or f"filter_{self._field}"

    ## @brief Read name/field/bounds/window/max_delta from this filter's QSettings group and
    ## apply them.
    ## @note max_delta round-trips through an empty string when disabled (None) — QSettings has
    ## no native way to distinguish "unset" from "set to None", so the same sentinel used by
    ## save_settings() and _open_max_delta_dialog() is used here too.
    def load_settings(self, s: QSettings) -> None:
        self._name    = str(s.value(f"{self.settings_group}/name", self._name))
        self._field   = str(s.value(f"{self.settings_group}/field", self._field))
        self._min_val = float(str(s.value(f"{self.settings_group}/min_val", self._min_val)))
        self._max_val = float(str(s.value(f"{self.settings_group}/max_val", self._max_val)))
        self._signal_filter.set_window(
            int(str(s.value(f"{self.settings_group}/window", self._signal_filter.window))))
        current_delta = self._signal_filter.max_delta
        stored_delta = str(s.value(f"{self.settings_group}/max_delta",
                                    "" if current_delta is None else current_delta))
        self._signal_filter.set_max_delta(float(stored_delta) if stored_delta else None)

    ## @brief Write current name/field/bounds/window/max_delta to this filter's QSettings group.
    def save_settings(self, s: QSettings) -> None:
        s.setValue(f"{self.settings_group}/name", self._name)
        s.setValue(f"{self.settings_group}/field", self._field)
        s.setValue(f"{self.settings_group}/min_val", self._min_val)
        s.setValue(f"{self.settings_group}/max_val", self._max_val)
        s.setValue(f"{self.settings_group}/window", self._signal_filter.window)
        max_delta = self._signal_filter.max_delta
        s.setValue(f"{self.settings_group}/max_delta", "" if max_delta is None else max_delta)

    ## @brief Return a QMenu with Set Field..., Set Name..., Set Range..., Set Window..., Set
    ## Outlier Threshold... and Reset actions.
    def get_menu(self) -> QMenu:
        menu = QMenu(f"{self._name} ({self._field})")
        self._menu = menu
        act_field      = QAction("Set Field...", menu)
        act_name       = QAction("Set Name...", menu)
        act_range      = QAction("Set Range...", menu)
        act_window     = QAction("Set Window...", menu)
        act_max_delta  = QAction("Set Outlier Threshold...", menu)
        act_reset      = QAction("Reset", menu)
        act_field.triggered.connect(self._open_field_dialog)
        act_name.triggered.connect(self._open_name_dialog)
        act_range.triggered.connect(self._open_range_dialog)
        act_window.triggered.connect(self._open_window_dialog)
        act_max_delta.triggered.connect(self._open_max_delta_dialog)
        act_reset.triggered.connect(self._signal_filter.reset)
        menu.addAction(act_field)
        menu.addAction(act_name)
        menu.addSeparator()
        menu.addAction(act_range)
        menu.addAction(act_window)
        menu.addAction(act_max_delta)
        menu.addSeparator()
        menu.addAction(act_reset)
        return menu

    ## @brief Prompt for a new field name. Resets the internal SignalFilter — outlier-rejection
    ## and moving-average state from the old field is meaningless for a different signal.
    ## @note Offers a selection of fields actually seen arriving from Connectors
    ## (Wiring.get_available_connector_fields()) when a Wiring reference is set and that list
    ## isn't empty; falls back to free text otherwise (no Wiring yet, or nothing has arrived
    ## yet to choose from). editable=True either way — a field not seen yet (e.g. right after
    ## startup, before the first message) must still be enterable by hand.
    def _open_field_dialog(self):
        available = self._wiring.get_available_connector_fields() if self._wiring is not None else []
        if available:
            items = available if self._field in available else [self._field] + available
            text, ok = QInputDialog.getItem(
                None, "Set Field", "Field tag:", items, items.index(self._field), editable=True)
        else:
            text, ok = QInputDialog.getText(None, "Set Field", "Field tag:", text=self._field)
        if ok and text and text != self._field:
            self._field = text
            self._signal_filter.reset()
            if self._menu is not None:
                self._menu.setTitle(f"{self._name} ({self._field})")
            self.configChanged.emit()

    ## @brief Prompt for a new display name — distinguishes multiple Filter instances beyond
    ## just their field (T123).
    def _open_name_dialog(self):
        text, ok = QInputDialog.getText(None, "Set Name", "Display name:", text=self._name)
        if ok and text and text != self._name:
            self._name = text
            if self._menu is not None:
                self._menu.setTitle(f"{self._name} ({self._field})")
            self.configChanged.emit()

    ## @brief Prompt for new min/max bounds.
    def _open_range_dialog(self):
        min_val, ok = QInputDialog.getDouble(None, "Set Range", "Min:", self._min_val, -1e6, 1e6, 2)
        if not ok:
            return
        max_val, ok = QInputDialog.getDouble(None, "Set Range", "Max:", self._max_val, -1e6, 1e6, 2)
        if not ok:
            return
        self._min_val = min_val
        self._max_val = max_val
        self.configChanged.emit()

    ## @brief Prompt for a new moving-average window size. Changing it clears the SignalFilter's
    ## accumulated window — see SignalFilter.set_window().
    def _open_window_dialog(self):
        window, ok = QInputDialog.getInt(
            None, "Set Window", "Moving average window size:", self._signal_filter.window, 1, 1000)
        if not ok:
            return
        self._signal_filter.set_window(window)
        self.configChanged.emit()

    ## @brief Prompt for a new outlier-rejection threshold. Free text rather than getDouble —
    ## max_delta is Optional[float], and getDouble has no way to represent "disabled". Leave the
    ## field empty to disable outlier rejection; invalid (non-empty, non-numeric) text is treated
    ## like Cancel, matching every other malformed-input path in this codebase (log/skip, not crash).
    def _open_max_delta_dialog(self):
        current = self._signal_filter.max_delta
        text, ok = QInputDialog.getText(
            None, "Set Outlier Threshold", "Max delta (empty = disabled):",
            text="" if current is None else str(current))
        if not ok:
            return
        text = text.strip()
        if not text:
            self._signal_filter.set_max_delta(None)
        else:
            try:
                self._signal_filter.set_max_delta(float(text))
            except ValueError:
                return
        self.configChanged.emit()

    ## @brief Validate and forward one data record.
    ## @param data ContractPayload from ConnectorManager — must contain the configured field key and 'time'.
    def process(self, data: ContractPayload):

        if self._field not in data or 'time' not in data:
            self._log.warning("required key missing: %s", data)
            return

        value = data[self._field]

        if not isinstance(value, (int, float)):
            self._log.warning("non-numeric value for '%s' : %s", self._field, value)
            return

        if not (self._min_val <= value <= self._max_val):
            self._log.warning("out of range '%s': %s", self._field, value)
            return

        result = self._signal_filter.update(float(value))
        if result is None:
            self._log.debug("outlier rejected for '%s': %s", self._field, value)
            return

        self.filterOutput.emit(self._field, float(data['time']), result)