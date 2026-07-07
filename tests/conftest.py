# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Session-wide test fixtures.

import pytest
from PySide6.QtCore import QSettings


## @brief Redirect every QSettings(org, app) instance created during the test session into a
## throwaway directory instead of the real ~/.config/PlotProcessControl/DiyPresso.ini.
## QSettings.setPath() is keyed by Format, and the two-argument QSettings(org, app) constructor
## resolves to NativeFormat — IniFormat is redirected too for any test that constructs QSettings
## with an explicit format. Applies for the whole session since it's global Qt process state;
## individual tests still isolate themselves from each other via s.remove(<group>) as before.
@pytest.fixture(scope="session", autouse=True)
def _isolate_qsettings(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("qsettings"))
    QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, path)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, path)
