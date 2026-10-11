# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper for InfluxCsvWriter. Provides the process() slot and get_menu() interface.

import logging
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QAction
from PySide6.QtWidgets import QMenu, QInputDialog
from ppc.processors.abc.processor import Processor
from ppc.processors.atomic.influx_csv_writer import InfluxCsvWriter
from ppc.contracts import ContractDict, ContractPayload


## @brief Qt-facing wrapper around InfluxCsvWriter.
## Owns the Processor instance, provides logging and the get_menu() hook for ModuleManager.
## @ingroup processing
class QtCsvWriter(QObject, Processor):

    input_type   = ContractDict  ##< Consumes parsed LP dicts via process().
    output_type  = None          ##< Sink — no output signal.
    display_name = "CSV Writer"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("csv_writer") stays internal/technical.

    configChanged = Signal()  ##< Emitted after a field/label change via "Configure Fields..." —
    ## ModuleManager reacts the same generic getattr() way already used for QtDataFilter,
    ## saving every processor's settings.

    ## @param parent Qt parent object.
    ## @param fields Forwarded to InfluxCsvWriter — None writes every field, a list narrows it.
    def __init__(self, parent=None, fields: list[str] | None = None):
        super().__init__(parent)
        self._writer = InfluxCsvWriter(fields=fields)
        self._log = logging.getLogger('ppc.csv_writer')




    ## @brief Forward one record to InfluxCsvWriter.
    ## @note Never raises — write failures are logged and the record is dropped.
    def process(self, data: ContractPayload):
        try:
            self._writer.process(data)
        except Exception as e:
            self._log.error("csv write failed: %s", e)




    ## @brief Return a QMenu with "Open Output Folder" and "Configure Fields..." actions.
    def get_menu(self) -> QMenu:
        menu = QMenu(self.tr("CSV Writer"))
        act_open = QAction(self.tr("Open Output Folder"), menu)
        act_open.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self._writer.data_history))
            )
        )
        act_fields = QAction(self.tr("Configure Fields..."), menu)
        act_fields.triggered.connect(self._open_fields_dialog)
        menu.addAction(act_open)
        menu.addAction(act_fields)
        return menu


    ## @brief Prompt for a comma-separated field list, each entry either "field" or
    ## "field=Label"; empty input means "write every field with its raw name".
    def _open_fields_dialog(self):
        text, ok = QInputDialog.getText(
            None, "CSV Fields",
            "Fields (field or field=Label, comma-separated, empty = all):",
            text=self._serialize_fields()
        )
        if not ok:
            return
        new_fields, new_labels = self._parse_fields(text)
        self._writer.set_fields(new_fields or None)
        self._writer.set_labels(new_labels)
        self.configChanged.emit()


    ## @brief Serialize the current field/label configuration into the same "field" /
    ## "field=Label" comma-separated text the Configure Fields... dialog shows and parses.
    def _serialize_fields(self) -> str:
        fields = self._writer.get_fields() or []
        labels = self._writer.get_labels()
        return ", ".join(f"{f}={labels[f]}" if f in labels else f for f in fields)


    ## @brief Parse the "field" / "field=Label" comma-separated text format into (fields, labels).
    @staticmethod
    def _parse_fields(text: str) -> tuple[list[str], dict[str, str]]:
        fields: list[str] = []
        labels: dict[str, str] = {}
        for entry in (e.strip() for e in text.split(",")):
            if not entry:
                continue
            field, _, label = entry.partition("=")
            field = field.strip()
            fields.append(field)
            if label.strip():
                labels[field] = label.strip()
        return fields, labels




    ## @brief Read the field/label configuration from this writer's QSettings group and apply
    ## it. Empty (nothing persisted) keeps the constructor defaults — same guard QtPlotTemplate's
    ## label load already uses.
    def load_settings(self, s) -> None:
        text = str(s.value(f"{self.settings_group}/fields", self._serialize_fields()))
        if text:
            fields, labels = self._parse_fields(text)
            self._writer.set_fields(fields or None)
            self._writer.set_labels(labels)


    ## @brief Write the current field/label configuration to this writer's QSettings group.
    def save_settings(self, s) -> None:
        s.setValue(f"{self.settings_group}/fields", self._serialize_fields())
