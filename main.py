# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Application entry point and main window.

import sys, logging
from pathlib import Path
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




_translator = QTranslator()
# Anchored to this file, not the CWD — starting from another directory must not lose the translation
_TRANSLATIONS_DIR = Path(__file__).resolve().parent / "translations"


## @brief Load and install a .qm translation file for the given locale, persisting the choice.
## @param locale Two-letter locale code (e.g. "de", "en", "nl"); maps to `translations/{locale}.qm`
## next to main.py.
## @return True if the translation file was found and installed, False otherwise (logged as warning).
def _load_language(locale: str) -> bool:
    path = _TRANSLATIONS_DIR / f"{locale}.qm"
    if _translator.load(str(path)):
        app = QApplication.instance()
        assert app is not None
        app.installTranslator(_translator)
        app_settings().setValue("app/language", locale)
        return True
    logging.getLogger('ppc.main').warning("Translation not loaded, running untranslated: %s", path)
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
        self._master_layout = QHBoxLayout()
        self._numeric_layout = QVBoxLayout()
        for w in self.module_manager.get_input_widgets():
            self._numeric_layout.addWidget(w)
        self._numeric_layout.addStretch()

        self._plot_layout = QVBoxLayout()
        for w in self.module_manager.get_plot_widgets():
            self._plot_layout.addWidget(w)

        self._master_layout.addLayout(self._numeric_layout)
        self._master_layout.addLayout(self._plot_layout)

        self._main_widget = QWidget()
        self._main_widget.setLayout(self._master_layout)
        self.setCentralWidget(self._main_widget)

        # A UI Element added/removed live (via the Modules menu, no restart) must join/leave
        # these same two layouts, not just ModuleManager's internal bookkeeping.
        self.module_manager.plotWidgetAdded.connect(self._on_plot_widget_added)
        self.module_manager.inputWidgetAdded.connect(self._on_input_widget_added)
        self.module_manager.uiWidgetRemoved.connect(self._on_ui_widget_removed)

        # Same for a Connector's status QLabel — live toggling a Connector in the Modules menu
        # must join/leave the status bar too, not just ConnectorManager's list.
        self.module_manager.connectorStatusWidgetAdded.connect(self._on_status_widget_added)
        self.module_manager.connectorStatusWidgetRemoved.connect(self._on_status_widget_removed)




    ## @brief Add a live-added plot widget to the plot layout.
    ## @note Not connected directly to self._plot_layout.addWidget — PySide6/Shiboken can fail to
    ## synthesize a dynamic slot wrapper for an overloaded built-in Qt method
    ## (QBoxLayout.addWidget(QWidget*, int stretch=0, Qt::Alignment=...)) connected straight to a
    ## Signal, raising "addMetaMethod: ... No Wrapper found" at connect() time. A plain Python
    ## slot sidesteps it — same reasoning as _on_status_widget_added() below.
    def _on_plot_widget_added(self, widget):
        self._plot_layout.addWidget(widget)


    ## @brief Insert a live-added input widget before the trailing addStretch() — plain
    ## addWidget() would land it visually below the stretch's empty space instead of
    ## immediately after the last existing input widget.
    def _on_input_widget_added(self, widget):
        self._numeric_layout.insertWidget(self._numeric_layout.count() - 1, widget)


    ## @brief Add a live-added Connector's status QLabel to the status bar.
    ## @note Not connected directly to self.statusBar().addPermanentWidget — same
    ## PySide6/Shiboken "No Wrapper found" failure as _on_plot_widget_added() above;
    ## addPermanentWidget(QWidget*, int stretch=0) is the overloaded built-in that broke it.
    def _on_status_widget_added(self, widget):
        self.statusBar().addPermanentWidget(widget)




    ## @brief Detach a live-removed UI element from whichever layout it was in and schedule
    ## its deletion. setParent(None) alone removes it from its layout — Qt layouts track
    ## membership via widget parentage, so no need to know (or search for) which of the two
    ## layouts it came from.
    def _on_ui_widget_removed(self, widget):
        widget.setParent(None)
        widget.deleteLater()


    ## @brief Remove a live-removed Connector's status QLabel from the status bar and schedule
    ## its deletion. Unlike _on_ui_widget_removed(), QStatusBar has its own removeWidget() —
    ## a permanent status bar widget isn't managed through a QLayout the way plot/input
    ## widgets are, so setParent(None) alone wouldn't detach it the same way.
    def _on_status_widget_removed(self, widget):
        self.statusBar().removeWidget(widget)
        widget.deleteLater()




    ## @note Qt calls this automatically on QEvent.Type.LanguageChange (e.g. after installTranslator()).
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    ## @brief Re-apply the translated window title, Language menu title and module menus.
    def _retranslate(self):
        self.setWindowTitle(self.tr("Plot, Process & Control"))
        self._menu_language.setTitle(self.tr("Language"))
        self.module_manager.retranslate_menus()




    ## @note Qt calls this automatically when the window is closing; disconnects all connectors first.
    def closeEvent(self, event):
        self.module_manager.close()
        super().closeEvent(event)




if __name__ == "__main__":
        # Started here, not at import: tests import this module, and LogController would
        # write into the real ~/ppc/log and prune the user's session logs.
        LogController()
        logging.getLogger('ppc').debug("Logger init OK")
        app = QApplication(sys.argv)
        s = app_settings()
        _load_language(cast(str, s.value("app/language", "de")))
        window = MainWindow()
        window.show()
        sys.exit(app.exec())
