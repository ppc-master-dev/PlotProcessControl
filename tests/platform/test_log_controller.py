# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for LogController (Singleton) and JsonFormatter.

import json
import logging
import sys
from pathlib import Path

import pytest

from ppc.platform.log_controller import JsonFormatter, LogController


## @brief Undo everything LogController.__init__ registers globally: the cached Singleton
## instance and the handlers it attached to the shared 'ppc' logger (logging.getLogger(name)
## returns the same object across instantiations regardless of Python object lifetime).
def _reset_singleton():
    logger = logging.getLogger('ppc')
    for h in list(logger.handlers):
        h.close()
        logger.removeHandler(h)
    if hasattr(LogController, 'inst'):
        del LogController.inst


@pytest.fixture
def isolated_log_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _reset_singleton()
    yield tmp_path
    _reset_singleton()


# ── Singleton behavior ────────────────────────────────────────────────────────

def test_returns_same_instance_on_repeated_construction(isolated_log_dir):
    a = LogController()
    b = LogController()
    assert a is b


def test_second_construction_does_not_reattach_handlers(isolated_log_dir):
    LogController()
    LogController()
    assert len(logging.getLogger('ppc').handlers) == 2


# ── Logger configuration ──────────────────────────────────────────────────────

def test_ppc_logger_configured_at_debug_level(isolated_log_dir):
    LogController()
    assert logging.getLogger('ppc').level == logging.DEBUG


def test_stream_handler_only_passes_warning_and_above(isolated_log_dir):
    LogController()
    stream_handlers = [h for h in logging.getLogger('ppc').handlers
                        if isinstance(h, logging.StreamHandler)
                        and not isinstance(h, logging.FileHandler)]
    assert len(stream_handlers) == 1
    assert stream_handlers[0].level == logging.WARNING


def test_file_handler_passes_debug_and_uses_json_formatter(isolated_log_dir):
    LogController()
    file_handlers = [h for h in logging.getLogger('ppc').handlers
                      if isinstance(h, logging.FileHandler)]
    assert len(file_handlers) == 1
    assert file_handlers[0].level == logging.DEBUG
    assert isinstance(file_handlers[0].formatter, JsonFormatter)


# ── Log directory / file setup ────────────────────────────────────────────────

def test_creates_log_directory_under_home(isolated_log_dir):
    LogController()
    assert (isolated_log_dir / "ppc" / "log").is_dir()


def test_creates_session_log_file(isolated_log_dir):
    ctrl = LogController()
    log_files = list((isolated_log_dir / "ppc" / "log").glob("*.log"))
    assert len(log_files) == 1
    assert ctrl._session_name in log_files[0].name


# ── _cleanup_logs() ────────────────────────────────────────────────────────────

def test_cleanup_keeps_only_two_most_recent_existing_logs(isolated_log_dir):
    log_dir = isolated_log_dir / "ppc" / "log"
    log_dir.mkdir(parents=True)
    for name in ["2020-01-01.log", "2020-01-02.log", "2020-01-03.log", "2020-01-04.log"]:
        (log_dir / name).touch()

    LogController()

    # the two oldest pre-existing files are gone; the two newest survive, plus this
    # session's own new log file — three total.
    remaining = sorted(p.name for p in log_dir.glob("*.log"))
    assert "2020-01-01.log" not in remaining
    assert "2020-01-02.log" not in remaining
    assert "2020-01-03.log" in remaining
    assert "2020-01-04.log" in remaining
    assert len(remaining) == 3


def test_cleanup_no_op_when_two_or_fewer_logs_exist(isolated_log_dir):
    log_dir = isolated_log_dir / "ppc" / "log"
    log_dir.mkdir(parents=True)
    (log_dir / "2020-01-01.log").touch()

    LogController()

    remaining = sorted(p.name for p in log_dir.glob("*.log"))
    assert "2020-01-01.log" in remaining
    assert len(remaining) == 2


# ── Startup ────────────────────────────────────────────────────────────────────

## @brief Integration tests import main.py; the logger must only start when the app runs, or
## every test session writes into the real ~/ppc/log and prunes the user's session logs.
def test_importing_main_does_not_start_the_logger(isolated_log_dir):
    import importlib
    import main
    importlib.reload(main)
    assert LogController.__dict__.get('inst') is None
    assert not (isolated_log_dir / "ppc" / "log").exists()
    assert logging.getLogger('ppc').handlers == []


# ── JsonFormatter ──────────────────────────────────────────────────────────────

def test_json_formatter_produces_valid_json_with_expected_fields():
    record = logging.LogRecord(
        name="ppc.test", level=logging.WARNING, pathname=__file__, lineno=1,
        msg="something went wrong: %s", args=("details",), exc_info=None,
    )
    entry = json.loads(JsonFormatter().format(record))
    assert entry["level"] == "WARNING"
    assert entry["logger"] == "ppc.test"
    assert entry["message"] == "something went wrong: details"
    assert "timestamp" in entry


def test_json_formatter_keeps_the_traceback_of_a_logged_exception():
    try:
        raise ValueError("bad value")
    except ValueError:
        record = logging.LogRecord(
            name="ppc.test", level=logging.ERROR, pathname=__file__, lineno=1,
            msg="processor failed", args=(), exc_info=sys.exc_info(),
        )
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "processor failed"
    assert entry["exception"].startswith("Traceback")
    assert entry["exception"].endswith("ValueError: bad value")


def test_json_formatter_omits_exception_key_without_one():
    record = logging.LogRecord(
        name="ppc.test", level=logging.ERROR, pathname=__file__, lineno=1,
        msg="plain error", args=(), exc_info=None,
    )
    assert "exception" not in json.loads(JsonFormatter().format(record))


# ── Session log file end to end ────────────────────────────────────────────────

## @brief The traceback has to reach the file a user sends in, not just the formatter's output —
## logged the way ProcessingManager does it, through a child of the 'ppc' logger.
def test_session_log_file_keeps_the_traceback_of_a_logged_exception(isolated_log_dir):
    ctrl = LogController()
    try:
        raise ValueError("bad value")
    except ValueError:
        logging.getLogger('ppc.processing_manager').exception("processor %r failed", "filter")

    log_file = isolated_log_dir / "ppc" / "log" / (ctrl._session_name + ".log")
    entries = [json.loads(line) for line in log_file.read_text().splitlines()]
    entry = next(e for e in entries if e["logger"] == "ppc.processing_manager")
    assert entry["message"] == "processor 'filter' failed"
    assert entry["exception"].startswith("Traceback")
    assert entry["exception"].endswith("ValueError: bad value")
