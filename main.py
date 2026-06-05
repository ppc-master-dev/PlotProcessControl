# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Application entry point and main window.

import sys, logging

from PySide6.QtGui import QAction
from PySide6.QtCore import QTranslator, QEvent, QSettings
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMenu,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
    )


from ppc.core.log_controller import LogController
from ppc.core.module_manager import ModuleManager


log_logic = LogController()
logging.getLogger('ppc').debug("Logger init OK")

_translator = QTranslator()

def _load_language(locale: str) -> bool:
    path = f"translations/{locale}.qm"
    if _translator.load(path):
        QApplication.instance().installTranslator(_translator)
        QSettings("PlotProcessControl", "DiyPresso").setValue("app/language", locale)
        return True
    return False


## @brief Application main window. Owns the layout, menus, status bar and signal wiring.
## Delegates all pipeline logic to ppc_modul_manager.
class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.modul_manager = ModuleManager(parent=self)

        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self.setMinimumSize(400,300)

        # Dynamic module menus
        self._module_menus = self.modul_manager.collect_menus()
        for menu in self._module_menus:
            self.menuBar().addMenu(menu)

        # Language Menu
        self._menu_language = QMenu(self.tr("Language"), self)

        for code, label in [("de", "Deutsch"), ("en", "English"), ("nl", "Nederlands")]:
            action = QAction(label, self)
            action.triggered.connect(lambda _, c=code: _load_language(c))
            self._menu_language.addAction(action)

        self.menuBar().addMenu(self._menu_language)
        # /Menus

        # Status Bar — each connector contributes its own label
        self.modul_manager.contribute_to_statusbar(self.statusBar())

        # Layouting
        self._masterLayout = QHBoxLayout()
        self._numericLayout = QVBoxLayout()
        for w in self.modul_manager.get_input_widgets():
            self._numericLayout.addWidget(w)
        self._numericLayout.addStretch()

        self._plotLayout = QVBoxLayout()
        for w in self.modul_manager.get_plot_widgets():
            self._plotLayout.addWidget(w)

        self._masterLayout.addLayout(self._numericLayout)
        self._masterLayout.addLayout(self._plotLayout)

        self._mainWidget = QWidget()
        self._mainWidget.setLayout(self._masterLayout)
        self.setCentralWidget(self._mainWidget)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self._menu_language.setTitle(self.tr("Language"))

    def closeEvent(self, event):
        self.modul_manager.disconnect()
        super().closeEvent(event)

if __name__ == "__main__":
        app = QApplication(sys.argv)
        s = QSettings("PlotProcessControl", "DiyPresso")
        _load_language(s.value("app/language", "de"))
        window = MainWindow()
        window.show()
        sys.exit(app.exec())
