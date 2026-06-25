# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic CSV writer. No Qt dependency, no session logic.

import csv
from pathlib import Path


## @brief Appends one row to a CSV file. Creates the file with a header if it does not exist yet.
## @ingroup processing
class CsvWriter:

    ## @brief Append one row, using data.keys() as the CSV header on first write.
    ## @note Does not enforce a fixed schema. A later call with extra keys raises ValueError
    ## (DictWriter rejects unknown fieldnames); a call with fewer keys silently leaves columns blank.
    def write(self, filepath: Path, data: dict):
        write_header = not filepath.exists()
        with open(filepath, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data.keys())
            if write_header:
                writer.writeheader()
            writer.writerow(data)
