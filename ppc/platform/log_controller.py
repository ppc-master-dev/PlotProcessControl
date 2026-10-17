# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Singleton logger. Configures the ppc root logger with JSON file output and console WARNING stream.

import logging
import json
import datetime
from pathlib import Path


## @brief Extends logging.Formatter to produce JSON output for the file handler
## @ingroup platform
class JsonFormatter(logging.Formatter):

    ## @brief Override of logging.Formatter.format() — returns a JSON string instead of
    ## plain text, for the file handler.
    ## @note A traceback from _log.exception() goes into its own "exception" key; without it
    ## the file would only say that something failed, never why.
    def format(self, record):
        entry = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)




## @brief Singleton logger. Configures the 'ppc' root logger once; keeps the last two session log files.
## @ingroup platform
class LogController:

    ## @brief Return the existing instance, constructing it once on first call.
    def __new__(cls):
        if not hasattr(cls, 'inst'):
            cls.inst = super().__new__(cls)
        return cls.inst


    ## @brief No-op after the first call — __new__ always returns the same instance, so this
    ## guard keeps handlers from being added twice.
    def __init__(self):
        if hasattr(self, '_initialized'):
            return

        self._log_dir = Path.home() / "ppc" / "log"
        self._log_dir.mkdir(parents=True, exist_ok=True)

        self._session_name = datetime.datetime.now().strftime("%Y-%m-%d_%Hh%Mm%Ss")
        self._cleanup_logs()

        self._logger = logging.getLogger('ppc')
        self._logger.setLevel(logging.DEBUG)

        self._stream_handler = logging.StreamHandler()
        self._stream_handler.setLevel(logging.WARNING)

        self._file_handler = logging.FileHandler(self._log_dir / (self._session_name + ".log"))
        self._file_handler.setLevel(logging.DEBUG)

        self._file_handler.setFormatter(JsonFormatter())

        self._logger.addHandler(self._stream_handler)
        self._logger.addHandler(self._file_handler)

        self._initialized = True


    ## @brief Delete all log files except the two most recent ones.
    ## @note Called once during __init__; do not call manually.
    def _cleanup_logs(self):
        loglist = sorted(self._log_dir.glob("*.log"))
        if len(loglist) > 2:
            for old in loglist[:-2]:
                old.unlink()
