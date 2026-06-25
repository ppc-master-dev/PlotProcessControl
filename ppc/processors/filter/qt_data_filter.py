# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt data filter: extracts and range-validates a single numeric field from parsed data dicts.

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction
from ppc.processors.atomic.signal_filter import SignalFilter
from ppc.processors.abc.processor import Processor
from ppc.contracts import ContractDict, FieldSample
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

    ## @param field     Field name to extract from the data dict.
    ## @param min_val   Lower bound (inclusive).
    ## @param max_val   Upper bound (inclusive).
    ## @param window    Moving average window size passed to SignalFilter.
    ## @param max_delta Outlier threshold passed to SignalFilter. None disables outlier rejection.
    ## @param parent    Qt parent object.
    def __init__(self, field: str, min_val: float, max_val: float,
                 window: int = 5, max_delta: float = None, parent=None):
        super().__init__(parent)
        self._field = field
        self._min_val = min_val
        self._max_val = max_val
        self._signal_filter = SignalFilter(window=window, max_delta=max_delta)
        self._log = logging.getLogger('ppc.data_filter')

    ## @brief Return the field this filter produces via filterOutput.
    ## @note For the eventual Wiring/Broker (T082): the one declaration a consumer matches against.
    def get_field(self) -> str:
        return self._field

    ## @brief Return a QMenu with a single "Reset" action that clears the internal SignalFilter state.
    def get_menu(self) -> QMenu:
        menu = QMenu(f"Filter ({self._field})")
        act_reset = QAction("Reset", menu)
        act_reset.triggered.connect(self._signal_filter.reset)
        menu.addAction(act_reset)
        return menu

    ## @brief Validate and forward one data record.
    ## @param data Parsed dict from InfluxParser — must contain the configured field key and 'time'.
    def process(self, data: dict):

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