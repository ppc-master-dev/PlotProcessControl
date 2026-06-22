# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Scrolling time-series plot widget based on pyqtgraph.

from collections import deque
from PySide6.QtCore import QDateTime, QEvent, QTimer
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction
import pyqtgraph as pg

_COLORS = [
    (220,  50,  50),
    ( 50, 120, 220),
    ( 50, 180,  80),
    (200, 150,  30),
]

## @defgroup ui UI Elements
## @brief How UI widgets are built — and the one thing missing: there is no UiElementManager.
##
## PlotTemplate and InputTemplate are plain Qt widgets instantiated directly by ModuleManager
## (_build_plot_widgets()/_build_input_widgets(), see @ref managers), unlike Connectors and
## Processors which go through Entry Points + a dedicated Manager. Field/range configuration is
## hardcoded at the call site instead of QSettings-driven.

## @brief Scrolling time-series plot widget. Displays one curve per field over a rolling time window.
## @ingroup ui
class PlotTemplate(pg.PlotWidget):
    ## @param fields         List of field names; one curve per field.
    ## @param name           Widget display name — shown as menu title, user-renameable at runtime.
    ## @param window_minutes Width of the visible time window in minutes.
    ## @param buffer_size    Samples to keep per field. Defaults to window_minutes * 60 (1 Hz assumption).
    def __init__(self, fields: list[str], name: str = "Plotmenu",
                 window_minutes: int = 10, buffer_size: int = None):
        super().__init__()
        self._fields     = fields
        self._plot_name  = name
        self._window_sec = window_minutes * 60
        if buffer_size is None:
            buffer_size = self._window_sec  # assumes at most 1 sample/sec

        self._y_label    = ' / '.join(fields)
        self._auto_range = True
        self._y_min      = 0.0
        self._y_max      = 100.0

        self.setBackground('w')
        self.setStyleSheet("border: 1px solid #888888; border-radius: 4px;")
        self.addLegend()

        self._dateAxis = pg.DateAxisItem()
        self._dateAxis.setLabel(self.tr('Time'))
        self.setAxisItems({'bottom': self._dateAxis})
        self.setLabel('left', self._y_label)
        self.enableAutoRange('y')
        self.disableAutoRange('x')

        self._menu = self._build_menu()

        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        self.setXRange(now - self._window_sec, now, padding=0)

        self._time_buffers: dict[str, deque] = {}
        self._value_buffers: dict[str, deque] = {}
        self._curves: dict[str, pg.PlotDataItem] = {}

        for i, field in enumerate(fields):
            self._time_buffers[field]  = deque(maxlen=buffer_size)
            self._value_buffers[field] = deque(maxlen=buffer_size)
            self._curves[field] = self.plot(
                [],
                [],
                pen=pg.mkPen(color=_COLORS[i % len(_COLORS)], width=2),
                name=field,
            )

        ## @note OT-security relevant: surfaces silent data loss (e.g. a stalled connector that
        ## never fires statusChanged) as a visible gap instead of a flatline that looks like valid data.
        self._watchdog = QTimer(self)
        self._watchdog.setInterval(10_000)
        self._watchdog.timeout.connect(self._inject_nan)
        self._watchdog.start()

    ## @brief Retranslates the time axis label on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._dateAxis.setLabel(self.tr('Time'))
        super().changeEvent(event)

    ## @brief Append a data point and advance the rolling time window.
    ## @param field     Must match one of the fields passed to __init__ — ModuleManager only
    ## connects Filters whose get_field() is in get_fields(), so a mismatch here can't happen (T082).
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value to plot.
    def replot(self, field: str, timestamp: float, value: float):
        self._watchdog.start()
        self._time_buffers[field].append(timestamp)
        self._value_buffers[field].append(value)
        self._curves[field].setData(
            list(self._time_buffers[field]),
            list(self._value_buffers[field]),
        )
        self.setXRange(timestamp - self._window_sec, timestamp, padding=0)

    ## @brief Return the fields this widget displays (one curve per field).
    ## @note For the eventual Wiring/Broker (T082): the declaration a Broker matches against
    ## the producing Filter's get_field().
    def get_fields(self) -> list[str]:
        return self._fields

    def get_menu(self) -> QMenu:
        return self._menu

    def _build_menu(self) -> QMenu:
        menu = QMenu(self._plot_name, self)

        act_rename = QAction("Rename...", menu)
        act_rename.triggered.connect(self._open_rename_dialog)

        self._act_auto = QAction("Auto Range", menu)
        self._act_auto.setCheckable(True)
        self._act_auto.setChecked(True)
        self._act_auto.toggled.connect(self._on_auto_range)

        self._act_range = QAction("Set Range...", menu)
        self._act_range.setEnabled(False)
        self._act_range.triggered.connect(self._open_range_dialog)

        act_label = QAction("Set Label...", menu)
        act_label.triggered.connect(self._open_label_dialog)

        menu.addAction(act_rename)
        menu.addSeparator()
        menu.addAction(self._act_auto)
        menu.addAction(self._act_range)
        menu.addSeparator()
        menu.addAction(act_label)
        return menu

    def _open_rename_dialog(self):
        text, ok = QInputDialog.getText(self, "Rename", "Name:", text=self._plot_name)
        if ok and text:
            self._plot_name = text
            self._menu.setTitle(text)

    def _on_auto_range(self, checked: bool):
        self._auto_range = checked
        self._act_range.setEnabled(not checked)
        if checked:
            self.enableAutoRange('y')
        else:
            self.setYRange(self._y_min, self._y_max)

    def _open_range_dialog(self):
        y_min, ok = QInputDialog.getDouble(self, "Y Range", "Min:", self._y_min, -1e6, 1e6, 1)
        if not ok:
            return
        y_max, ok = QInputDialog.getDouble(self, "Y Range", "Max:", self._y_max, -1e6, 1e6, 1)
        if not ok:
            return
        self._y_min = y_min
        self._y_max = y_max
        self.setYRange(y_min, y_max)

    def _open_label_dialog(self):
        text, ok = QInputDialog.getText(self, "Y Label", "Label:", text=self._y_label)
        if ok and text:
            self._y_label = text
            self.setLabel('left', text)

    ## @brief Append a NaN sample to every curve, breaking the line to mark a data gap.
    def _inject_nan(self):
        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        nan = float('nan')
        for field in self._curves:
            self._time_buffers[field].append(now)
            self._value_buffers[field].append(nan)
            self._curves[field].setData(
                list(self._time_buffers[field]),
                list(self._value_buffers[field]),
            )
        self.setXRange(now - self._window_sec, now, padding=0)
