# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Qt wrapper for InfluxCsvWriter. Provides the process() slot and get_menu() interface.

import logging
from PySide6.QtCore import QObject, QUrl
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
    capability   = "in"
    display_name = "CSV Writer"  ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("csv_writer") stays internal/technical.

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
        menu = QMenu("CSV Writer")
        act_open = QAction("Open Output Folder", menu)
        act_open.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self._writer.data_history))
            )
        )
        act_fields = QAction("Configure Fields...", menu)
        act_fields.triggered.connect(self._open_fields_dialog)
        menu.addAction(act_open)
        menu.addAction(act_fields)
        return menu

    ## @brief Prompt for a comma-separated field list, each entry either "field" or
    ## "field=Label"; empty input means "write every field with its raw name".
    def _open_fields_dialog(self):
        fields = self._writer.get_fields() or []
        labels = self._writer.get_labels()
        current = ", ".join(f"{f}={labels[f]}" if f in labels else f for f in fields)
        text, ok = QInputDialog.getText(
            None, "CSV Fields",
            "Fields (field or field=Label, comma-separated, empty = all):", text=current
        )
        if not ok:
            return
        new_fields, new_labels = [], {}
        for entry in (e.strip() for e in text.split(",")):
            if not entry:
                continue
            field, _, label = entry.partition("=")
            field = field.strip()
            new_fields.append(field)
            if label.strip():
                new_labels[field] = label.strip()
        self._writer.set_fields(new_fields or None)
        self._writer.set_labels(new_labels)
