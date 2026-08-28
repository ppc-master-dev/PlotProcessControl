# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Session-aware CSV processor for InfluxDB-parsed data dicts. No Qt dependency.

import datetime
from pathlib import Path
from ppc.processors.abc.processor import Processor
from ppc.processors.atomic.csv_writer import CsvWriter
from ppc.contracts import ContractPayload


## @brief Manages the per-session CSV file and enriches each record with a wall-clock timestamp.
## Delegates the actual file write to CsvWriter.
## @ingroup processing
class InfluxCsvWriter(Processor):

    ## @param data_history Root folder for per-day session subfolders. Defaults to ~/ppc/DataHistory.
    ## @param fields Field names to write, or None to write every field present in each record.
    ## @param labels Field name -> CSV header label overrides. Fields not present in this dict
    ## keep their raw name as header.
    def __init__(self, data_history: Path | None = None, fields: list[str] | None = None,
                 labels: dict[str, str] | None = None):
        self._data_history = data_history or Path.home() / "ppc" / "DataHistory"
        self._data_history.mkdir(parents=True, exist_ok=True)
        self._writer = CsvWriter()
        self._fields = fields
        self._labels = labels or {}

    @property
    def data_history(self):
        return self._data_history

    ## @brief Return the configured field selection, or None if every field is written.
    def get_fields(self) -> list[str] | None:
        return self._fields

    ## @brief Set the field selection. Pass None to write every field present in each record.
    def set_fields(self, fields: list[str] | None):
        self._fields = fields

    ## @brief Return the configured field -> CSV header label overrides.
    def get_labels(self) -> dict[str, str]:
        return dict(self._labels)

    ## @brief Set field→CSV header label overrides. Pass None or {} to use raw field names.
    def set_labels(self, labels: dict[str, str] | None):
        self._labels = labels or {}

    ## @brief Enrich one record with wall-clock time and append it to today's session file.
    ## @param data Dict with field names as keys; 'time' is kept as the raw device timestamp.
    ## @note Picks the first *.csv found in today's folder via glob() if one exists — not
    ## necessarily the file from the current session if multiple CSVs were left in the folder.
    ## @note If a field selection is set, it narrows data.items() before the timestamp is merged
    ## in — time_str is always written regardless of the selection. Label overrides are applied
    ## after narrowing, renaming the surviving keys into CSV headers.
    ## @warning Changing the field selection or labels mid-session changes the row's keys, which
    ## CsvWriter.write() doesn't reconcile against an existing header (see its own @note).
    def process(self, data: ContractPayload):
        now = datetime.datetime.now()
        if self._fields is not None:
            data = {k: v for k, v in data.items() if k in self._fields}
        if self._labels:
            data = {self._labels.get(k, k): v for k, v in data.items()}
        enriched = {'time_str': now.strftime("%Y-%m-%dT%H:%M:%S"), **data}

        today = self._data_history / now.strftime("%Y-%m-%d")
        today.mkdir(parents=True, exist_ok=True)

        existing = next(today.glob("*.csv"), None)
        filepath = existing if existing else today / now.strftime("%Hh%Mm%Ss.csv")

        self._writer.write(filepath, enriched)
