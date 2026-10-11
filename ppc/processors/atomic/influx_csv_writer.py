# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Session-aware CSV processor for InfluxDB-parsed data dicts. No Qt dependency.

import datetime
import logging
from pathlib import Path
from ppc.processors.abc.processor import Processor
from ppc.processors.atomic.csv_writer import CsvWriter
from ppc.contracts import ContractPayload

## @brief Root folder for per-day session subfolders when none is passed. Read at construction,
## not bound as a default argument, so the test session can redirect it.
DEFAULT_DATA_HISTORY = Path.home() / "ppc" / "DataHistory"


## @brief Manages the per-session CSV file and enriches each record with a wall-clock timestamp.
## Delegates the actual file write to CsvWriter, which keeps the column set grow-only.
## A session is this instance's lifetime: it writes one file of its own, named by its first
## record's time, and starts a new one in the next day's folder at midnight. If the session file
## is locked by another program (Excel on Windows opens a CSV write-protected), the session
## continues in a new `<session>_partN.csv` next to it.
## @ingroup processing
class InfluxCsvWriter(Processor):

    ## @param data_history Root folder for per-day session subfolders. Defaults to ~/ppc/DataHistory.
    ## @param fields Field names to write, or None to write every field present in each record.
    ## @param labels Field name -> CSV header label overrides. Fields not present in this dict
    ## keep their raw name as header.
    def __init__(self, data_history: Path | None = None, fields: list[str] | None = None,
                 labels: dict[str, str] | None = None):
        self._data_history = data_history or DEFAULT_DATA_HISTORY
        self._data_history.mkdir(parents=True, exist_ok=True)
        self._writer = CsvWriter()
        self._fields = fields
        self._labels = labels or {}
        self._cached_date: str | None = None  ##< Invalidates _cached_filepath on day rollover.
        self._cached_filepath: Path | None = None
        self._session_stem = ""  ##< Session file name without .csv — the base for part files.
        self._part = 1           ##< Number of the file currently written within this session/day.
        self._log = logging.getLogger('ppc.influx_csv_writer')




    ## @brief Return the root folder for per-day session subfolders.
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
    ## @note If a field selection is set, it narrows data.items() before the timestamp is merged
    ## in — time_str is always written regardless of the selection. Label overrides are applied
    ## after narrowing, renaming the surviving keys into CSV headers.
    ## @note Column order starts with 'time', then time_str, then the fields in arrival order —
    ## the row's key order only matters for a file's first row (CsvWriter appends later keys).
    ## @note Changing the field selection or labels mid-session never drops a column — a newly
    ## selected field or a renamed label is appended as a new column, the old one stays and is
    ## empty from then on.
    def process(self, data: ContractPayload):
        now = datetime.datetime.now()
        if self._fields is not None:
            data = {k: v for k, v in data.items() if k in self._fields}
        if self._labels:
            data = {self._labels.get(k, k): v for k, v in data.items()}
        time = {'time': data['time']} if 'time' in data else {}
        enriched = {**time, 'time_str': now.strftime("%Y-%m-%dT%H:%M:%S"), **data}

        filepath = self._get_filepath(now)
        try:
            self._writer.write(filepath, enriched)
        except PermissionError as e:
            self._cached_filepath = self._next_part_path(filepath.parent)
            self._log.warning("%s is locked (%s), continuing in %s",
                              filepath.name, e.strerror, self._cached_filepath.name)
            self._writer.write(self._cached_filepath, enriched)




    ## @brief Return this session's filepath, caching it for the rest of the calendar day.
    ## @note mkdir() only runs once per day rollover instead of once per record — uncached, on an
    ## HDD (5–15 ms per seek) that capped logging at roughly 25–60 Hz and blocked the Qt event
    ## loop meanwhile. Never appends to a file it didn't start: another session's file (an
    ## earlier run, or a second writer started within the same second) carries other columns.
    def _get_filepath(self, now: datetime.datetime) -> Path:
        date_str = now.strftime("%Y-%m-%d")
        if self._cached_date != date_str:
            today = self._data_history / date_str
            today.mkdir(parents=True, exist_ok=True)
            self._cached_filepath = self._unused_path(today, now.strftime("%Hh%Mm%Ss"))
            self._session_stem = self._cached_filepath.stem
            self._part = 1
            self._cached_date = date_str
        assert self._cached_filepath is not None
        return self._cached_filepath


    ## @brief Advance to the next part file of this session that does not exist yet.
    ## @note Only PermissionError switches files: any other OSError (disk full, folder gone) would
    ## fail the same way in a new file and just leave a trail of them behind. A second failure in
    ## the new part propagates, so one record never opens more than one new file.
    def _next_part_path(self, folder: Path) -> Path:
        while True:
            self._part += 1
            path = folder / f"{self._session_stem}_part{self._part}.csv"
            if not path.exists():
                return path


    ## @brief First file name in folder not taken yet: stem.csv, then stem_2.csv, stem_3.csv, ...
    @staticmethod
    def _unused_path(folder: Path, stem: str) -> Path:
        path, n = folder / f"{stem}.csv", 2
        while path.exists():
            path, n = folder / f"{stem}_{n}.csv", n + 1
        return path
