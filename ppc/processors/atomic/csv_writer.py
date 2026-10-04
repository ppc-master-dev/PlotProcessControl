# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic CSV writer. No Qt dependency, no session logic.

import csv
import os
from pathlib import Path


## @brief Appends rows to a CSV file whose column set only ever grows.
## The first row's keys become the header. A later row with a key not seen yet appends that key
## as a new last column and rewrites the header line; a row missing a known key leaves its cell
## empty. Columns are never dropped or reordered, so every value stays under the header it was
## written with — a device field that is only sent sometimes (e.g. an error code) can't shift
## the columns after it.
## @note Earlier rows are not padded when a column is added — they just end before it, which
## CSV readers (pandas, Excel, csv.reader) treat as empty cells.
## @ingroup processing
class CsvWriter:

    def __init__(self):
        self._filepath: Path | None = None
        self._columns: list[str] = []  ##< Header of _filepath, in file order.

    ## @brief Append one row to filepath, growing the header first if data has a new key.
    def write(self, filepath: Path, data: dict):
        if filepath != self._filepath:
            self._filepath = filepath
            self._columns = self._read_header(filepath)
        new = [k for k in data if k not in self._columns]
        write_header = bool(new) and not self._columns
        if new:
            self._columns += new
            if not write_header:
                self._rewrite_header(filepath)
        with open(filepath, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._columns, restval="")
            if write_header:
                writer.writeheader()
            writer.writerow(data)

    ## @brief Return the header of an existing file, or [] if there is none yet — lets a writer
    ## continue a file it did not start without forgetting its columns.
    @staticmethod
    def _read_header(filepath: Path) -> list[str]:
        if not filepath.exists():
            return []
        with open(filepath, newline="") as f:
            return next(csv.reader(f), [])

    ## @brief Replace the file's first line with the current header, keeping every row below.
    ## @note Written to a temp file in the same folder and swapped in via os.replace() — an
    ## interrupted rewrite leaves the old file intact instead of a truncated one. Copies the
    ## whole file, which is fine at the rate new columns appear (a few times per session).
    def _rewrite_header(self, filepath: Path):
        tmp = filepath.with_name(filepath.name + ".tmp")
        with open(filepath, newline="") as src, open(tmp, "w", newline="") as dst:
            src.readline()
            csv.writer(dst).writerow(self._columns)
            for line in src:
                dst.write(line)
        os.replace(tmp, filepath)
