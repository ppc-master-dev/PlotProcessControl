# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Session-aware CSV processor for InfluxDB-parsed data dicts. No Qt dependency.

import datetime
from pathlib import Path
from ppc.processors.abc.processor import Processor
from ppc.processors.atomic.csv_writer import CsvWriter


## @brief Manages the per-session CSV file and enriches each record with a wall-clock timestamp.
## Delegates the actual file write to CsvWriter.
## @ingroup processing
class InfluxCsvWriter(Processor):

    def __init__(self, data_history: Path = None):
        self._data_history = data_history or Path.home() / "ppc" / "DataHistory"
        self._data_history.mkdir(parents=True, exist_ok=True)
        self._writer = CsvWriter()

    @property
    def data_history(self):
        return self._data_history

    ## @brief Enrich one record with wall-clock time and append it to today's session file.
    ## @param data Dict with field names as keys; 'time' is kept as the raw device timestamp.
    ## @note Picks the first *.csv found in today's folder via glob() if one exists — not
    ## necessarily the file from the current session if multiple CSVs were left in the folder.
    def process(self, data: dict):
        now = datetime.datetime.now()
        enriched = {'time_str': now.strftime("%Y-%m-%dT%H:%M:%S"), **data}

        today = self._data_history / now.strftime("%Y-%m-%d")
        today.mkdir(parents=True, exist_ok=True)

        existing = next(today.glob("*.csv"), None)
        filepath = existing if existing else today / now.strftime("%Hh%Mm%Ss.csv")

        self._writer.write(filepath, enriched)
