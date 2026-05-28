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
    QLabel
    )


from ppc.ui.widgets.input import InputTemplate
from ppc.ui.widgets.plot import PlotTemplate
from ppc.controllers.log_controller import LogController
from ppc.controllers.modul_manager import ModuleManager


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

        # Plot Widget
        self.myGraph = PlotTemplate(["temperature"])

        # Input
        self.inputlane1 = InputTemplate()

        # Connectors Menu
        self._menu_connectors = QMenu(self.tr("Connectors"), self)
        self._action_connect = QAction(self.tr("Connect"), self)
        self._action_disconnect = QAction(self.tr("Disconnect"), self)
        self._action_configure = QAction(self.tr("Configure..."), self)

        self._action_connect.triggered.connect(
            self.modul_manager.connect
        )
        self._action_disconnect.triggered.connect(
            self.modul_manager.disconnect
        )
        self._action_configure.triggered.connect(
            lambda: self.modul_manager.open_connector_config(self)
        )

        self._menu_connectors.addAction(self._action_connect)
        self._menu_connectors.addAction(self._action_disconnect)
        self._menu_connectors.addSeparator()
        self._menu_connectors.addAction(self._action_configure)
        self.menuBar().addMenu(self._menu_connectors)

        # Language Menu
        self._menu_language = QMenu(self.tr("Language"), self)

        for code, label in [("de", "Deutsch"), ("en", "English"), ("nl", "Nederlands")]:
            action = QAction(label, self)
            action.triggered.connect(lambda _, c=code: _load_language(c))
            self._menu_language.addAction(action)

        self.menuBar().addMenu(self._menu_language)
        # /Menus

        # Status Bar
        self._status_label = QLabel()
        self.statusBar().addPermanentWidget(self._status_label)
        self._on_connection_status("MQTT", False)

        # Layouting
        self._masterLayout = QHBoxLayout()
        self._numericLayout = QVBoxLayout()
        self._numericLayout.addWidget(self.inputlane1)
        self._numericLayout.addStretch()

        self._plotLayout = QVBoxLayout()
        self._plotLayout.addWidget(self.myGraph)

        self._masterLayout.addLayout(self._numericLayout)
        self._masterLayout.addLayout(self._plotLayout)

        self._mainWidget = QWidget()
        self._mainWidget.setLayout(self._masterLayout)
        self.setCentralWidget(self._mainWidget)

        # Signal switch
        self.modul_manager.filterOutput.connect(self.myGraph.replot)
        self.inputlane1.valueOutput.connect(self.modul_manager.send)
        self.modul_manager.connectionStatus.connect(self._on_connection_status)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self._menu_connectors.setTitle(self.tr("Connectors"))
        self._action_connect.setText(self.tr("Connect"))
        self._action_disconnect.setText(self.tr("Disconnect"))
        self._action_configure.setText(self.tr("Configure..."))
        self._menu_language.setTitle(self.tr("Language"))

    def _on_connection_status(self, name: str, connected: bool):
        if connected:
            self._status_label.setText(f"{name} ●")
            self._status_label.setStyleSheet("color: green;")
        else:
            self._status_label.setText(f"{name} ○")
            self._status_label.setStyleSheet("color: red;")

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
