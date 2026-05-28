# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt input filter: extracts a single numeric field from a data dict without range validation.

from PySide6.QtCore import (QObject, Signal)
import logging

## @brief Qt filter: extracts one numeric field from a data dict without range validation.
## Intended for input widget feeds where range is enforced by the widget's validator.
class QtInputFilter(QObject):

    filterOutput = Signal(str, float)  ##< (field: str, value: float)

    ## @param field  Field name to extract from the data dict.
    ## @param parent Qt parent object.
    def __init__(self, field: str, parent=None):
        super().__init__(parent)
        self._field = field
        self._log = logging.getLogger('ppc.input_filter')

    ## @brief Extract the configured field and emit filterOutput.
    ## @param data Parsed dict — must contain the configured field key.
    def process(self, data: dict):

        if self._field not in data:
            self._log.warning("required key missing: %s", data)
            return

        value = data[self._field]

        if not isinstance(value, (int, float)):
            self._log.warning("non-numeric value for '%s' : %s", self._field, value)
            return

        self.filterOutput.emit(self._field, float(value))
