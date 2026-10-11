# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt text filter: extracts a single string field from parsed data dicts.

from PySide6.QtCore import QObject, Signal, QSettings
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction
from ppc.processors.abc.processor import Processor
from ppc.contracts import ContractDict, ContractPayload, TextSample
import logging


## @brief Qt filter: extracts one string field from a parsed data dict and truncates it to
## max_len. Emits filterOutput(field, timestamp, value) for every string value of that field.
## Mirror of QtDataFilter: it drops strings, this one drops everything else. No range gate and
## no SignalFilter — neither has a meaning for text.
## @note Empty strings pass. A device that reports "no error" as an empty value would
## otherwise leave its last error frozen on display.
## @ingroup processing
class QtTextFilter(QObject, Processor):

    input_type   = ContractDict  ##< Consumes parsed LP dicts via process().
    output_type  = TextSample    ##< Produces (field, timestamp, value: str) via filterOutput.
    display_name = "Text Filter" ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("text_filter") stays internal/technical.

    filterOutput = Signal(str, float, str)  ##< (field: str, timestamp: float, value: str) —
    ## same name as QtDataFilter's signal, so Wiring connects either producer the same way.
    configChanged = Signal()  ##< Emitted after a field/name/length change via the menu —
    ## ModuleManager reacts by persisting settings and re-resolving Wiring.

    ## @param field   Field name to extract from the data dict.
    ## @param max_len Longest string passed on; longer ones are cut and marked with "…".
    ## @param parent  Qt parent object.
    def __init__(self, field: str, max_len: int = 40, parent=None):
        super().__init__(parent)
        self._name = "Text Filter"  ##< User-settable display name, same role as QtDataFilter's.
        self._field = field
        self._max_len = max_len
        self._log = logging.getLogger('ppc.text_filter')
        self._menu: QMenu | None = None  ##< Kept to retitle on field rename — see QtDataFilter.
        self._wiring = None  ##< Set post-construction via set_wiring(), see QtDataFilter.




    # ── Field and wiring ──────────────────────────────────────────────────────

    ## @brief Return the field this filter produces via filterOutput.
    def get_field(self) -> str:
        return self._field

    ## @brief Give this filter a reference to Wiring, for "Set Field..." to offer a live
    ## selection of fields seen arriving from Connectors instead of free text.
    def set_wiring(self, wiring):
        self._wiring = wiring




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Group name this filter's settings live under — its Entry Point key, with a
    ## field-derived fallback for instances not created via ModuleLoader (e.g. in tests).
    @property
    def settings_group(self) -> str:
        return self._module_key or f"text_filter_{self._field}"


    ## @brief Read name, field and max length from this filter's QSettings group.
    def load_settings(self, s: QSettings) -> None:
        g = self.settings_group
        self._name    = str(s.value(f"{g}/name", self._name))
        self._field   = str(s.value(f"{g}/field", self._field))
        self._max_len = int(str(s.value(f"{g}/max_len", self._max_len)))

    ## @brief Write name, field and max length to this filter's QSettings group.
    def save_settings(self, s: QSettings) -> None:
        s.setValue(f"{self.settings_group}/name", self._name)
        s.setValue(f"{self.settings_group}/field", self._field)
        s.setValue(f"{self.settings_group}/max_len", self._max_len)




    # ── Menu ──────────────────────────────────────────────────────────────────

    ## @brief Return a fresh "Set Field.../Set Name.../Set Max Length..." QMenu titled
    ## "<name> (<field>)".
    def get_menu(self) -> QMenu:
        menu = QMenu(f"{self._name} ({self._field})")
        self._menu = menu
        act_field   = QAction(self.tr("Set Field..."), menu)
        act_name    = QAction(self.tr("Set Name..."), menu)
        act_max_len = QAction(self.tr("Set Max Length..."), menu)
        act_field.triggered.connect(self._open_field_dialog)
        act_name.triggered.connect(self._open_name_dialog)
        act_max_len.triggered.connect(self._open_max_len_dialog)
        menu.addAction(act_field)
        menu.addAction(act_name)
        menu.addSeparator()
        menu.addAction(act_max_len)
        return menu


    ## @brief Prompt for the field — a pick list of fields seen from Connectors when Wiring is
    ## set, free text otherwise.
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
            self._retitle_menu()
            self.configChanged.emit()


    ## @brief Prompt for the display name shown in the menu title.
    def _open_name_dialog(self):
        text, ok = QInputDialog.getText(None, "Set Name", "Display name:", text=self._name)
        if ok and text and text != self._name:
            self._name = text
            self._retitle_menu()
            self.configChanged.emit()


    ## @brief Prompt for the maximum text length; longer values are cut with an ellipsis.
    def _open_max_len_dialog(self):
        max_len, ok = QInputDialog.getInt(
            None, "Set Max Length", "Max characters:", self._max_len, 1, 1000)
        if ok and max_len != self._max_len:
            self._max_len = max_len
            self.configChanged.emit()


    ## @brief Update the cached menu's "name (field)" title after a rename.
    def _retitle_menu(self):
        if self._menu is not None:
            self._menu.setTitle(f"{self._name} ({self._field})")




    # ── Data flow ─────────────────────────────────────────────────────────────

    ## @brief Emit this filter's string field from a record, cut to max_len; records without
    ## the field are skipped silently, non-string values with a warning.
    def process(self, data: ContractPayload):

        if 'time' not in data:
            self._log.warning("required key 'time' missing: %s", data)
            return
        # Not an error: every Filter sees every record — see QtDataFilter.process().
        if self._field not in data:
            return

        value = data[self._field]

        if not isinstance(value, str):
            self._log.warning("non-string value for '%s' : %s", self._field, value)
            return

        if len(value) > self._max_len:
            value = value[:self._max_len - 1] + "…"

        self.filterOutput.emit(self._field, float(data['time']), value)
