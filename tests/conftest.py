# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Session-wide test fixtures.

import pytest
from PySide6.QtCore import QSettings


## @brief Redirect every QSettings(org, app) instance created during the test session into a
## throwaway directory instead of the real ~/.config/PlotProcessControl/DiyPresso.conf.
## QSettings.setPath() is keyed by Format, and the two-argument QSettings(org, app) constructor
## resolves to NativeFormat — IniFormat is redirected too for any test that constructs QSettings
## with an explicit format. Applies for the whole session since it's global Qt process state;
## individual tests still isolate themselves from each other via s.remove(<group>) as before.
@pytest.fixture(scope="session", autouse=True)
def _isolate_qsettings(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("qsettings"))
    QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, path)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, path)


## @brief Redirect the CSV writer's default root into a throwaway directory instead of the real
## ~/ppc/DataHistory. Integration tests build the real object graph, whose QtCsvWriter passes no
## path of its own — without this, every run would leave CSV files next to the user's recordings.
@pytest.fixture(scope="session", autouse=True)
def _isolate_data_history(tmp_path_factory):
    from ppc.processors.atomic import influx_csv_writer
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(influx_csv_writer, "DEFAULT_DATA_HISTORY", tmp_path_factory.mktemp("data_history"))
        yield


## @brief Configure the modules for a DiyPresso-like device, for tests that exercise bootstrap,
## subscription and wiring mechanics against a configured install. The shipped config.py is
## device-neutral on purpose (no field, tag or subscription preset) — these tests need concrete
## values, not those of a fresh install. Patches the shared dicts in place, so every manager
## that imported them sees the same values; monkeypatch restores them after the test.
@pytest.fixture
def device_config(monkeypatch):
    from ppc.config import PROCESSOR_CONFIG, UI_CONFIG
    monkeypatch.setitem(PROCESSOR_CONFIG, "data_filter",
                        {"field": "t_act", "min_val": 0.0, "max_val": 130.0,
                         "window": 5, "max_delta": None})
    monkeypatch.setitem(UI_CONFIG, "plot_t_act", {"subscribe": ["t_act", "r_lvl"]})
    monkeypatch.setitem(UI_CONFIG, "input_t_set", {"name": "Temperature", "tag": "t_set",
                                                   "min_val": 0.0, "max_val": 130.0})
    monkeypatch.setitem(UI_CONFIG, "display_board", {"name": "Status Board",
                                                     "subscribe": ["t_act"]})
