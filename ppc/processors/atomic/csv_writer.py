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

    ## @brief Start without a file — the header is read on the first write() to a path.
    def __init__(self):
        self._filepath: Path | None = None
        self._columns: list[str] = []  ##< Header of _filepath, in file order.




    ## @brief Append one row to filepath, growing the header first if data has a new key.
    ## @note The grown column set is only kept once the row is on disk — if the header rewrite or
    ## the append fails (e.g. the file is locked by another program), the next call sees the new
    ## key again and retries instead of writing rows one cell longer than the file's header.
    def write(self, filepath: Path, data: dict):
        if filepath != self._filepath:
            self._filepath = filepath
            self._columns = self._read_header(filepath)
        columns = self._columns + [k for k in data if k not in self._columns]
        write_header = not self._columns
        if len(columns) > len(self._columns) and not write_header:
            self._rewrite_header(filepath, columns)
        with open(filepath, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns, restval="")
            if write_header:
                writer.writeheader()
                self._columns = columns  # on disk now, even if the row below fails
            writer.writerow(data)
        self._columns = columns


    ## @brief Return the header of an existing file, or [] if there is none yet — lets a writer
    ## continue a file it did not start without forgetting its columns.
    @staticmethod
    def _read_header(filepath: Path) -> list[str]:
        if not filepath.exists():
            return []
        with open(filepath, newline="") as f:
            return next(csv.reader(f), [])


    ## @brief Replace the file's first line with columns, keeping every row below.
    ## @note Written to a temp file in the same folder and swapped in via os.replace() — an
    ## interrupted rewrite leaves the old file intact instead of a truncated one, and a failed
    ## swap removes the temp file again. Copies the whole file, which is fine at the rate new
    ## columns appear (a few times per session).
    @staticmethod
    def _rewrite_header(filepath: Path, columns: list[str]):
        tmp = filepath.with_name(filepath.name + ".tmp")
        try:
            with open(filepath, newline="") as src, open(tmp, "w", newline="") as dst:
                src.readline()
                csv.writer(dst).writerow(columns)
                for line in src:
                    dst.write(line)
            os.replace(tmp, filepath)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
