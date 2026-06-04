# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic CSV writer for InfluxDB-parsed data dicts. No Qt dependency.

import csv, datetime
from pathlib import Path
from ppc.core.processor import Processor

## @brief Appends incoming data dicts to a per-session CSV file.
## Creates a new file on the first write of the day, appends on all subsequent calls.
class InfluxCsvWriter(Processor):
    def __init__(self):
        self.DataHistory = Path.home() / "ppc" / "DataHistory"
        self.DataHistory.mkdir(parents=True, exist_ok=True) # candidate for LogFile


    ## @brief Write one record to today's CSV file.
    ## @param data Dict with field names as keys; 'time' must be a Unix timestamp float.
    ## @note Mutates data['time'] — converts the float timestamp to a human-readable string in place.
    def process(self, data: dict):
        data = data.copy()
        now = datetime.datetime.now()
        currentDate=now.strftime("%Y-%m-%d")
        today = self.DataHistory / currentDate
        today.mkdir(parents=True, exist_ok=True)

        data['time'] = datetime.datetime.fromtimestamp(data['time']).strftime("%Y-%m-%d %H:%M:%S")

        if not any(today.iterdir()):
            filename = now.strftime("%Hh%Mm%Ss")
            filepath = today / (filename + ".csv")
            with open(filepath, "w", newline="") as csvFile:
                writer = csv.DictWriter(csvFile, fieldnames=data.keys())
                writer.writeheader()
                writer.writerow(data)
        else:
            filepath = next(today.glob("*.csv"))
            with open(filepath, "a", newline="") as csvFile:
                writer = csv.DictWriter(csvFile, fieldnames=data.keys())
                writer.writerow(data)