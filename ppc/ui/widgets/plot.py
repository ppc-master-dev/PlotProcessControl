# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Scrolling time-series plot widget based on pyqtgraph.

from collections import deque
from PySide6.QtCore import QDateTime, QEvent, QTimer
import pyqtgraph as pg

_COLORS = [
    (220,  50,  50),
    ( 50, 120, 220),
    ( 50, 180,  80),
    (200, 150,  30),
]

## @brief Scrolling time-series plot widget. Displays one curve per field over a rolling time window.
class PlotTemplate(pg.PlotWidget):
    ## @param fields     List of field names; one curve per field.
    ## @param window_minutes Width of the visible time window in minutes.
    ## @param buffer_size    Samples to keep per field. Defaults to window_minutes * 60 (1 Hz assumption).
    def __init__(self, fields: list[str], window_minutes: int = 10, buffer_size: int = None):
        super().__init__()
        self._window_sec = window_minutes * 60
        if buffer_size is None:
            buffer_size = self._window_sec  # assumes at most 1 sample/sec

        self.setBackground('w')
        self.setStyleSheet("border: 1px solid #888888; border-radius: 4px;")
        self.addLegend()

        self._dateAxis = pg.DateAxisItem()
        self._dateAxis.setLabel(self.tr('Time'))
        self.setAxisItems({'bottom': self._dateAxis})
        self.setLabel('left', ' / '.join(fields))
        self.setYRange(0, 120)
        self.disableAutoRange('x')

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
    ## @param field     Must match one of the fields passed to __init__. Unknown fields are silently ignored.
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value to plot.
    def replot(self, field: str, timestamp: float, value: float):
        if field not in self._curves:
            return
        self._watchdog.start()
        self._time_buffers[field].append(timestamp)
        self._value_buffers[field].append(value)
        self._curves[field].setData(
            list(self._time_buffers[field]),
            list(self._value_buffers[field]),
        )
        self.setXRange(timestamp - self._window_sec, timestamp, padding=0)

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
