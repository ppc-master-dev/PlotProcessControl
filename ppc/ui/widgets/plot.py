# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Scrolling time-series plot widget based on pyqtgraph.

from collections import deque
from PySide6.QtCore import QDateTime, QEvent, QTimer
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction
from ppc.contracts import FieldSample
import pyqtgraph as pg

_COLORS = [
    (220,  50,  50),
    ( 50, 120, 220),
    ( 50, 180,  80),
    (200, 150,  30),
]

## @defgroup ui UI Elements
## @brief How UI widgets are built: QtPlotTemplate and QtInputTemplate are discovered via Entry Points
## ("ppc.ui_elements") and managed by UiElementManager, mirroring the Connector/Processor pattern.

## @brief Scrolling time-series plot widget. Displays one curve per field over a rolling time window.
## Curves are allocated lazily on the first replot() call for a given field — the widget is
## field-agnostic at construction time. Field set grows as data arrives; instance identity
## (name) is fully decoupled from which fields end up being displayed.
## @ingroup ui
class QtPlotTemplate(pg.PlotWidget):

    input_type  = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample().
    output_type = None         ##< Pure display sink — no output signal.
    capability  = "in"

    ## @param name           Widget display name — shown as menu title, user-renameable at runtime.
    ## @param window_minutes Width of the visible time window in minutes.
    ## @param buffer_size    Samples to keep per field. Defaults to window_minutes * 60 (1 Hz assumption).
    def __init__(self, name: str = "Plotmenu",
                 window_minutes: int = 10, buffer_size: int | None = None):
        super().__init__()
        self._plot_name  = name
        self._window_sec = window_minutes * 60
        self._buffer_size = buffer_size if buffer_size is not None else self._window_sec

        self._y_label    = ""
        self._auto_range = True
        self._y_min      = 0.0
        self._y_max      = 100.0

        self.setBackground('w')
        self.setStyleSheet("border: 1px solid #888888; border-radius: 4px;")
        self.addLegend()

        self._dateAxis = pg.DateAxisItem()
        self._dateAxis.setLabel(self.tr('Time'))
        self.setAxisItems({'bottom': self._dateAxis})
        self.enableAutoRange('y')
        self.disableAutoRange('x')

        self._menu = self._build_menu()

        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        self.setXRange(now - self._window_sec, now, padding=0)

        self._time_buffers: dict[str, deque] = {}
        self._value_buffers: dict[str, deque] = {}
        self._curves: dict[str, pg.PlotDataItem] = {}
        self._watchdogs: dict[str, QTimer] = {}  ##< One per field — see _allocate_curve().

    ## @brief Retranslates the time axis label on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._dateAxis.setLabel(self.tr('Time'))
        super().changeEvent(event)

    ## @brief Receive a field sample, allocating a new curve on first encounter of a field.
    ## @param field     Field name — curve is created lazily if not yet seen.
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value to plot.
    def on_field_sample(self, field: str, timestamp: float, value: float):
        if field not in self._curves:
            self._allocate_curve(field)
        self._watchdogs[field].start()
        self._time_buffers[field].append(timestamp)
        self._value_buffers[field].append(value)
        self._curves[field].setData(
            list(self._time_buffers[field]),
            list(self._value_buffers[field]),
        )
        self.setXRange(timestamp - self._window_sec, timestamp, padding=0)

    ## @brief Return the fields currently displayed (grows as new fields arrive via replot()).
    def get_fields(self) -> list[str]:
        return list(self._curves.keys())

    def _allocate_curve(self, field: str):
        color = _COLORS[len(self._curves) % len(_COLORS)]
        self._time_buffers[field]  = deque(maxlen=self._buffer_size)
        self._value_buffers[field] = deque(maxlen=self._buffer_size)
        self._curves[field] = self.plot([], [], pen=pg.mkPen(color=color, width=2), name=field)
        if not self._y_label:
            self._y_label = field
            self.setLabel('left', self._y_label)

        ## @note OT-security relevant: surfaces silent data loss on THIS field (e.g. a stalled
        ## connector that never fires statusChanged) as a visible gap instead of a flatline that
        ## looks like valid data. One watchdog per field — a live field on the same widget must
        ## not mask another field going silent (see T088, which made one widget multi-field).
        watchdog = QTimer(self)
        watchdog.setInterval(10_000)
        watchdog.timeout.connect(lambda f=field: self._inject_nan(f))
        watchdog.start()
        self._watchdogs[field] = watchdog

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

    ## @brief Append a NaN sample to one field's curve, breaking its line to mark a data gap.
    ## @param field The field whose watchdog timed out — only this curve gets the gap.
    def _inject_nan(self, field: str):
        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        self._time_buffers[field].append(now)
        self._value_buffers[field].append(float('nan'))
        self._curves[field].setData(
            list(self._time_buffers[field]),
            list(self._value_buffers[field]),
        )
        self.setXRange(now - self._window_sec, now, padding=0)
