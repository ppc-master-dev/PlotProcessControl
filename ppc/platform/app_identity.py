# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Application identity for QSettings — org/app name plus a factory for the shared handle.

## @defgroup platform Platform
## @brief Cross-cutting application infrastructure with no domain knowledge — logging setup,
## QSettings identity. Distinct from Managers, which orchestrate the four module domains
## (Connectors, Processing, UI). Not uniformly Qt-free: LogController needs only stdlib, but
## QSettings is itself a Qt type, so app_settings() necessarily touches PySide6. The shared
## trait across `platform/` is domain-agnosticism, not Qt-avoidance — this code would look the
## same in any PySide6 app, regardless of what the app's domain is.

from PySide6.QtCore import QSettings

## @ingroup platform
QSETTINGS_ORG = "PlotProcessControl"
## @ingroup platform
QSETTINGS_APP = "DiyPresso"

## @brief Construct a QSettings handle for this application's persisted store.
## @note Every caller previously wrote out QSettings(QSETTINGS_ORG, QSETTINGS_APP) itself —
## centralized here after the pattern showed up at 15+ call sites.
## @ingroup platform
def app_settings() -> QSettings:
    return QSettings(QSETTINGS_ORG, QSETTINGS_APP)
