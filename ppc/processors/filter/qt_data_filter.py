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
## The internal SignalFilter is configured via `window` and `max_delta` constructor parameters.
## @ingroup processing
class QtDataFilter(QObject, Processor):

    input_type  = ContractDict  ##< Consumes parsed LP dicts via process().
    output_type = FieldSample   ##< Produces (field, timestamp, value) via filterOutput.
    capability  = "inout"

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
        self._field = field
        self._min_val = min_val
        self._max_val = max_val
        self._signal_filter = SignalFilter(window=window, max_delta=max_delta)
        self._log = logging.getLogger('ppc.data_filter')
        self._menu: QMenu | None = None  ##< Kept to retitle on field rename — get_menu() is
        ## called once at startup by ProcessingManager.collect_menus(), not rebuilt live.

    ## @brief Return the field this filter produces via filterOutput.
    def get_field(self) -> str:
        return self._field

    ## @brief Group name this filter's settings live under — its Entry Point key (e.g.
    ## "data_filter_level"), stable across a field rename, unlike deriving it from the field
    ## itself would be. Falls back to a field-derived name for instances not created via
    ## ModuleLoader (e.g. direct construction in tests).
    @property
    def settings_group(self) -> str:
        return self._module_key or f"filter_{self._field}"

    ## @brief Read field/bounds from this filter's QSettings group and apply them.
    def load_settings(self, s: QSettings) -> None:
        self._field   = str(s.value(f"{self.settings_group}/field", self._field))
        self._min_val = float(str(s.value(f"{self.settings_group}/min_val", self._min_val)))
        self._max_val = float(str(s.value(f"{self.settings_group}/max_val", self._max_val)))

    ## @brief Write current field/bounds to this filter's QSettings group.
    def save_settings(self, s: QSettings) -> None:
        s.setValue(f"{self.settings_group}/field", self._field)
        s.setValue(f"{self.settings_group}/min_val", self._min_val)
        s.setValue(f"{self.settings_group}/max_val", self._max_val)

    ## @brief Return a QMenu with Set Field..., Set Range... and Reset actions.
    def get_menu(self) -> QMenu:
        menu = QMenu(f"Filter ({self._field})")
        self._menu = menu
        act_field = QAction("Set Field...", menu)
        act_range = QAction("Set Range...", menu)
        act_reset = QAction("Reset", menu)
        act_field.triggered.connect(self._open_field_dialog)
        act_range.triggered.connect(self._open_range_dialog)
        act_reset.triggered.connect(self._signal_filter.reset)
        menu.addAction(act_field)
        menu.addAction(act_range)
        menu.addSeparator()
        menu.addAction(act_reset)
        return menu

    ## @brief Prompt for a new field name. Resets the internal SignalFilter — outlier-rejection
    ## and moving-average state from the old field is meaningless for a different signal.
    def _open_field_dialog(self):
        text, ok = QInputDialog.getText(None, "Set Field", "Field tag:", text=self._field)
        if ok and text and text != self._field:
            self._field = text
            self._signal_filter.reset()
            if self._menu is not None:
                self._menu.setTitle(f"Filter ({self._field})")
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