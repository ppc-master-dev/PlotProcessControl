# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Application entry point and main window.

import sys, logging
from typing import cast

from PySide6.QtGui import QAction
from PySide6.QtCore import QTranslator, QEvent
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMenu,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
    )

from ppc.platform.log_controller import LogController
from ppc.platform.app_identity import app_settings
from ppc.managers.module_manager import ModuleManager

log_logic = LogController()
logging.getLogger('ppc').debug("Logger init OK")

_translator = QTranslator()

## @brief Load and install a .qm translation file for the given locale, persisting the choice.
## @param locale Two-letter locale code (e.g. "de", "en", "nl"); maps to `translations/{locale}.qm`.
## @return True if the translation file was found and installed, False otherwise.
def _load_language(locale: str) -> bool:
    path = f"translations/{locale}.qm"
    if _translator.load(path):
        app = QApplication.instance()
        assert app is not None
        app.installTranslator(_translator)
        app_settings().setValue("app/language", locale)
        return True
    return False

## @brief Application main window. Owns the layout, menus, status bar and signal wiring.
## Delegates all pipeline logic to ModuleManager.
## @ingroup managers
class MainWindow(QMainWindow):

    ## @brief Build the main window: construct ModuleManager, collect module/language menus,
    ## wire the status bar, and lay out plot/input widgets in a fixed two-column split.
    def __init__(self):
        super().__init__()

        self.module_manager = ModuleManager(parent=self)

        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self.setMinimumSize(400,300)

        self._module_menus = self.module_manager.collect_menus()
        for menu in self._module_menus:
            self.menuBar().addMenu(menu)

        self._menu_language = QMenu(self.tr("Language"), self)

        for code, label in [("de", "Deutsch"), ("en", "English"), ("nl", "Nederlands")]:
            action = QAction(label, self)
            action.triggered.connect(lambda _, c=code: _load_language(c))
            self._menu_language.addAction(action)

        self.menuBar().addMenu(self._menu_language)

        self.module_manager.contribute_to_statusbar(self.statusBar())

        ## @todo Replace the fixed QHBoxLayout/QVBoxLayout split with a QDockWidget-based layout.
        self._masterLayout = QHBoxLayout()
        self._numericLayout = QVBoxLayout()
        for w in self.module_manager.get_input_widgets():
            self._numericLayout.addWidget(w)
        self._numericLayout.addStretch()

        self._plotLayout = QVBoxLayout()
        for w in self.module_manager.get_plot_widgets():
            self._plotLayout.addWidget(w)

        self._masterLayout.addLayout(self._numericLayout)
        self._masterLayout.addLayout(self._plotLayout)

        self._mainWidget = QWidget()
        self._mainWidget.setLayout(self._masterLayout)
        self.setCentralWidget(self._mainWidget)

    ## @note Qt calls this automatically on QEvent.Type.LanguageChange (e.g. after installTranslator()).
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self._menu_language.setTitle(self.tr("Language"))

    ## @note Qt calls this automatically when the window is closing; disconnects all connectors first.
    def closeEvent(self, event):
        self.module_manager.close()
        super().closeEvent(event)

if __name__ == "__main__":
        app = QApplication(sys.argv)
        s = app_settings()
        _load_language(cast(str, s.value("app/language", "de")))
        window = MainWindow()
        window.show()
        sys.exit(app.exec())
