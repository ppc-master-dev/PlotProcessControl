# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt data filter: extracts and range-validates a single numeric field from parsed data dicts.

from PySide6.QtCore import QObject, Signal, QSettings
from PySide6.QtWidgets import QMenu, QInputDialog, QMessageBox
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
## multiple Filter instances beyond just their field, e.g. two filters both on
## different fields still benefit from a name more descriptive than the raw field tag.
## @ingroup processing
class QtDataFilter(QObject, Processor):

    input_type   = ContractDict  ##< Consumes parsed LP dicts via process().
    output_type  = FieldSample   ##< Produces (field, timestamp, value) via filterOutput.
    display_name = "Filter"      ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("data_filter") stays internal/technical.

    filterOutput = Signal(str, float, float)  ##< (field: str, timestamp: float, value: float)
    configChanged = Signal()  ##< Emitted after field/range change via the menu — ModuleManager
    ## reacts by persisting settings and re-resolving Wiring (get_field() may now return
    ## something else, so any existing connection built against the old field is stale).

    ## @param field     Field name to extract from the data dict.
    ## @param min_val   Lower bound (inclusive). None means unbounded below.
    ## @param max_val   Upper bound (inclusive). None means unbounded above.
    ## @param window    Moving average window size passed to SignalFilter.
    ## @param max_delta Outlier threshold passed to SignalFilter. None disables outlier rejection.
    ## @param parent    Qt parent object.
    def __init__(self, field: str, min_val: float | None, max_val: float | None,
                 window: int = 5, max_delta: float | None = None, parent=None):
        super().__init__(parent)
        self._name = "Filter"  ##< User-settable display name, separate from the field it
        ## tracks — distinguishes multiple Filter instances beyond just their field.
        self._field = field
        self._min_val = min_val
        self._max_val = max_val
        self._signal_filter = SignalFilter(window=window, max_delta=max_delta)
        self._log = logging.getLogger('ppc.data_filter')
        self._menu: QMenu | None = None  ##< The most recently built menu, kept to retitle it on
        ## a rename. get_menu() rebuilds it on every call; since the rename dialog is modal, this
        ## is always the menu the dialog was opened from.
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Set Field..."
        ## a live list of fields arriving from Connectors. None until then (e.g. in tests, or
        ## before ModuleManager finishes wiring), in which case the dialog falls back to free text.




    # ── Field and wiring ──────────────────────────────────────────────────────

    ## @brief Return the field this filter produces via filterOutput.
    def get_field(self) -> str:
        return self._field


    ## @brief Give this filter a reference to Wiring, for "Set Field..." to offer a live
    ## selection of fields seen arriving from Connectors instead of free text.
    ## @note Setter, not a constructor param — ModuleLoader.instantiate() builds this instance
    ## from Entry Points before Wiring exists; ModuleManager calls this once, right after.
    def set_wiring(self, wiring):
        self._wiring = wiring




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Group name this filter's settings live under — its Entry Point key (e.g.
    ## "data_filter_level"), stable across a field rename, unlike deriving it from the field
    ## itself would be. Falls back to a field-derived name for instances not created via
    ## ModuleLoader (e.g. direct construction in tests).
    @property
    def settings_group(self) -> str:
        return self._module_key or f"filter_{self._field}"


    ## @brief Read name/field/bounds/window/max_delta from this filter's QSettings group and
    ## apply them.
    ## @note min_val/max_val/max_delta round-trip through an empty string when disabled (None) —
    ## QSettings has no native way to distinguish "unset" from "set to None".
    def load_settings(self, s: QSettings) -> None:
        g = self.settings_group
        self._name    = str(s.value(f"{g}/name", self._name))
        self._field   = str(s.value(f"{g}/field", self._field))
        self._min_val = self._load_optional_float(s, f"{g}/min_val", self._min_val)
        self._max_val = self._load_optional_float(s, f"{g}/max_val", self._max_val)
        self._load_window(s, f"{g}/window")
        self._signal_filter.set_max_delta(
            self._load_optional_float(s, f"{g}/max_delta", self._signal_filter.max_delta))


    ## @brief Apply the stored window size. An invalid stored value (not an integer, or < 1)
    ## keeps the current window and is logged — failing every record would disable the filter.
    def _load_window(self, s: QSettings, key: str) -> None:
        stored = s.value(key, self._signal_filter.window)
        try:
            self._signal_filter.set_window(int(str(stored)))
        except ValueError:
            self._log.warning("invalid stored window %r for '%s', keeping %d",
                              stored, self._field, self._signal_filter.window)


    ## @brief Read an optional float setting; an empty string means None (no bound).
    @staticmethod
    def _load_optional_float(s: QSettings, key: str, current: float | None) -> float | None:
        stored = str(s.value(key, "" if current is None else current))
        return float(stored) if stored else None


    ## @brief Write current name/field/bounds/window/max_delta to this filter's QSettings group.
    def save_settings(self, s: QSettings) -> None:
        s.setValue(f"{self.settings_group}/name", self._name)
        s.setValue(f"{self.settings_group}/field", self._field)
        s.setValue(f"{self.settings_group}/min_val", self._optional_setting(self._min_val))
        s.setValue(f"{self.settings_group}/max_val", self._optional_setting(self._max_val))
        s.setValue(f"{self.settings_group}/window", self._signal_filter.window)
        s.setValue(f"{self.settings_group}/max_delta",
                   self._optional_setting(self._signal_filter.max_delta))


    ## @brief Store None as an empty string — QSettings has no portable null.
    @staticmethod
    def _optional_setting(value: float | None) -> float | str:
        return "" if value is None else value




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return a QMenu with Set Field..., Set Name..., Set Range..., Set Window..., Set
    ## Outlier Threshold... and Reset actions.
    def get_menu(self) -> QMenu:
        menu = QMenu(f"{self._name} ({self._field})")
        self._menu = menu
        act_field      = QAction(self.tr("Set Field..."), menu)
        act_name       = QAction(self.tr("Set Name..."), menu)
        act_range      = QAction(self.tr("Set Range..."), menu)
        act_window     = QAction(self.tr("Set Window..."), menu)
        act_max_delta  = QAction(self.tr("Set Outlier Threshold..."), menu)
        act_reset      = QAction(self.tr("Reset"), menu)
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
    ## just their field.
    def _open_name_dialog(self):
        text, ok = QInputDialog.getText(None, "Set Name", "Display name:", text=self._name)
        if ok and text and text != self._name:
            self._name = text
            if self._menu is not None:
                self._menu.setTitle(f"{self._name} ({self._field})")
            self.configChanged.emit()


    ## @brief Prompt for new min/max bounds; either left empty means unbounded on that side.
    ## Min > Max is refused with a warning — it would silently reject every value.
    def _open_range_dialog(self):
        min_val, ok = self._prompt_optional_float("Set Range", "Min (empty = no lower bound):",
                                                  self._min_val)
        if not ok:
            return
        max_val, ok = self._prompt_optional_float("Set Range", "Max (empty = no upper bound):",
                                                  self._max_val)
        if not ok:
            return
        if min_val is not None and max_val is not None and min_val > max_val:
            QMessageBox.warning(None, "Set Range",
                                f"Min ({min_val:g}) is greater than Max ({max_val:g}) — "
                                "every value would be rejected. Range left unchanged.")
            return
        self._min_val = min_val
        self._max_val = max_val
        self.configChanged.emit()


    ## @brief Free-text prompt for an Optional[float] — getDouble has no way to represent
    ## "disabled". Empty text means None; comma or dot decimal separator. Invalid (non-empty,
    ## non-numeric) text is treated like Cancel, matching every other malformed-input path in
    ## this codebase (log/skip, not crash).
    ## @return (value, ok)
    @staticmethod
    def _prompt_optional_float(title: str, label: str,
                               current: float | None) -> tuple[float | None, bool]:
        text, ok = QInputDialog.getText(None, title, label,
                                        text="" if current is None else f"{current:g}")
        if not ok:
            return None, False
        text = text.strip().replace(',', '.')
        if not text:
            return None, True
        try:
            return float(text), True
        except ValueError:
            return None, False


    ## @brief Prompt for a new moving-average window size. Changing it clears the SignalFilter's
    ## accumulated window — see SignalFilter.set_window().
    def _open_window_dialog(self):
        window, ok = QInputDialog.getInt(
            None, "Set Window", "Moving average window size:", self._signal_filter.window, 1, 1000)
        if not ok:
            return
        self._signal_filter.set_window(window)
        self.configChanged.emit()


    ## @brief Prompt for a new outlier-rejection threshold; empty disables outlier rejection.
    def _open_max_delta_dialog(self):
        max_delta, ok = self._prompt_optional_float(
            "Set Outlier Threshold", "Max delta (empty = disabled):", self._signal_filter.max_delta)
        if not ok:
            return
        self._signal_filter.set_max_delta(max_delta)
        self.configChanged.emit()




    # ── Data flow ─────────────────────────────────────────────────────────────

    ## @brief Validate and forward one data record.
    ## @param data ContractPayload from ConnectorManager — must contain the configured field key and 'time'.
    def process(self, data: ContractPayload):

        if 'time' not in data:
            self._log.warning("required key 'time' missing: %s", data)
            return
        # Not an error: every Filter sees every record, and with several Filters on one stream
        # most records carry someone else's field (e.g. t_act arriving at the t_set Filter).
        if self._field not in data:
            return

        value = data[self._field]

        if not isinstance(value, (int, float)):
            self._log.warning("non-numeric value for '%s' : %s", self._field, value)
            return

        if ((self._min_val is not None and value < self._min_val)
                or (self._max_val is not None and value > self._max_val)):
            self._log.warning("out of range '%s': %s", self._field, value)
            return

        result = self._signal_filter.update(float(value))
        if result is None:
            self._log.debug("outlier rejected for '%s': %s", self._field, value)
            return

        self.filterOutput.emit(self._field, float(data['time']), result)