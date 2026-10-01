# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Pure-rendering half of the Plot widget — pyqtgraph curves, axes, dual-axis layout.
## No buffering, no watchdogs, no menu; see plot_controller.py for that.

from PySide6.QtCore import QDateTime, QEvent
import pyqtgraph as pg
## @note Stub-resolution workaround, not a real dependency change: pyqtgraph's own type stubs
## resolve `pg.ViewBox` ambiguously against the identically-named submodule it lives in,
## which pyright then treats as Unknown/None and cascades into false "optional member access"
## errors on every attribute touched through it. The concrete class path sidesteps that —
## same class, same object, at runtime `pg.ViewBox is ViewBox` is True.
from pyqtgraph.graphicsItems.ViewBox.ViewBox import ViewBox

_COLORS = [
    (220,  50,  50),
    ( 50, 120, 220),
    ( 50, 180,  80),
    (200, 150,  30),
]
MAX_CURVES = len(_COLORS)  ##< Curves beyond this would repeat a color — the subscribe dialog caps here.

## @brief Scrolling time-series plot rendering. Displays one curve per field over a rolling
## time window. Curves are allocated lazily via allocate_curve() — this class has no opinion
## on when that happens, the controller decides based on its own buffer/subscription state.
## @note Two Y scales, not N: the first field to arrive owns the main ViewBox and left axis;
## every field after that shares one secondary ViewBox and right axis, X-linked to the main
## one (pyqtgraph's standard multi-axis recipe — PlotItem only has four fixed axis slots, so a
## true one-axis-per-field scheme would need manually laying out extra AxisItems in additional
## GraphicsLayout columns). Right for the two-field case this widget actually serves (e.g.
## t_act °C vs. r_lvl %); revisit if a third independently-scaled field ever shows up.
## @ingroup ui
class PlotView(pg.PlotWidget):

    ## @param window_sec Width of the visible time window, in seconds.
    def __init__(self, window_sec: int):
        super().__init__()
        self._window_sec = window_sec
        self._y_label = ""
        self._right_label = ""

        self.setBackground('w')
        self.setStyleSheet("border: 1px solid #888888; border-radius: 4px;")
        self.addLegend()

        self._dateAxis = pg.DateAxisItem()
        self._dateAxis.setLabel(self.tr('Time'))
        self.setAxisItems({'bottom': self._dateAxis})
        self.enableAutoRange('y')
        self.disableAutoRange('x')

        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        # pyright resolves setXRange() against a stub overload that pre-fills `padding`,
        # flagging this explicit one as a duplicate — false positive, verified at runtime
        # (pyqtgraph's real setXRange() takes padding as a normal keyword argument).
        self.setXRange(now - self._window_sec, now, padding=0)  # pyright: ignore[reportCallIssue]

        self._curves: dict[str, pg.PlotDataItem] = {}
        self._right_vb: ViewBox | None = None  ##< Created lazily on the second distinct
        ## field (see _ensure_right_axis()); every field after the first shares this one.

    ## @brief Retranslates the time axis label on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._dateAxis.setLabel(self.tr('Time'))
        super().changeEvent(event)

    ## @brief Return the fields currently rendered (grows as allocate_curve() is called).
    def get_fields(self) -> list[str]:
        return list(self._curves.keys())

    ## @brief Allocate a new curve for a field not yet seen. No-op guard is the caller's job —
    ## calling this twice for the same field creates a second, orphaned curve.
    def allocate_curve(self, field: str):
        color = _COLORS[len(self._curves) % len(_COLORS)]

        if not self._curves:
            # First field: main ViewBox, left axis.
            self._curves[field] = self.plot([], [], pen=pg.mkPen(color=color, width=2), name=field)
            self._y_label = field
            self.setLabel('left', self._y_label)
        else:
            # Every field after the first shares one secondary ViewBox/right axis.
            self._ensure_right_axis()
            assert self._right_vb is not None  # just created/guaranteed by _ensure_right_axis()
            curve = pg.PlotDataItem([], [], pen=pg.mkPen(color=color, width=2), name=field)
            self._right_vb.addItem(curve)
            if self.plotItem is not None and self.plotItem.legend is not None:
                self.plotItem.legend.addItem(curve, field)
            self._curves[field] = curve
            if not self._right_label:
                self._right_label = field
                self.getAxis('right').setLabel(self._right_label)

    ## @brief Push new (times, values) into a field's curve and roll the visible window to `now`.
    def update_curve(self, field: str, times: list, values: list, now: float):
        self._curves[field].setData(times, values)
        self.setXRange(now - self._window_sec, now, padding=0)  # pyright: ignore[reportCallIssue]

    ## @brief Remove every curve and right-axis allocation. Buffers/watchdogs are the
    ## controller's own state — this only tears down what this view itself owns.
    ## @note Named reset(), not clear() — pg.PlotWidget.__init__() binds 'clear' (among other
    ## names) as an *instance* attribute pointing at self.plotItem.clear (setattr(self, 'clear',
    ## ...)), which would silently shadow a same-named subclass method since instance
    ## attributes win over class methods in Python's lookup. A method literally named clear()
    ## here would never run — it'd resolve to plotItem.clear() instead.
    ## @note Disconnects sigResized before dropping _right_vb — _ensure_right_axis() reconnects
    ## it unconditionally on next use; without disconnecting first, a second subscribe cycle
    ## would leave _sync_right_view() connected twice, tripling on a third, etc.
    def reset(self):
        if self.plotItem is not None:
            self.plotItem.clear()
            if self.plotItem.legend is not None:
                self.plotItem.legend.clear()
        if self._right_vb is not None:
            assert self.plotItem is not None and self.plotItem.vb is not None
            self.plotItem.vb.sigResized.disconnect(self._sync_right_view)
            self._right_vb.clear()
            self.scene().removeItem(self._right_vb)
            self._right_vb = None
            self.showAxis('right', False)
        self._right_label = ""
        self._y_label = ""
        self._curves.clear()

    ## @brief Create the secondary ViewBox/right axis on first use (pyqtgraph's standard
    ## multi-axis recipe: a second ViewBox sharing the scene, X-linked to the main one, with
    ## its own independent Y range). No-op if already created.
    ## @note self.showAxis()/self.getAxis()/self.scene() go through self directly — PlotWidget's
    ## __getattr__ forwards any *callable* attribute it doesn't itself define to self.plotItem
    ## at runtime (same reason self.setLabel() already worked elsewhere in this file). `vb` is a
    ## plain ViewBox instance, not a method, so that forwarding doesn't apply to it (verified —
    ## it raises AttributeError) — self.plotItem.vb is used instead, with an assert: the stub
    ## types self.plotItem as PlotItem | None (it's briefly None before __init__ constructs it),
    ## but by the time any widget method runs it's always set.
    def _ensure_right_axis(self):
        if self._right_vb is not None:
            return
        assert self.plotItem is not None and self.plotItem.vb is not None
        self._right_vb = ViewBox()
        self.showAxis('right')
        self.scene().addItem(self._right_vb)
        self.getAxis('right').linkToView(self._right_vb)
        self._right_vb.setXLink(self.plotItem.vb)
        self._right_vb.enableAutoRange(ViewBox.YAxis)
        self.plotItem.vb.sigResized.connect(self._sync_right_view)
        self._sync_right_view()

    ## @brief Keep the secondary ViewBox's screen geometry matched to the main one — pyqtgraph
    ## doesn't do this automatically for a manually added ViewBox, so without this the right
    ## axis's curves drift out of alignment with the main plot on any resize.
    def _sync_right_view(self):
        if self._right_vb is None:
            return
        assert self.plotItem is not None and self.plotItem.vb is not None
        self._right_vb.setGeometry(self.plotItem.vb.sceneBoundingRect())
        self._right_vb.linkedViewChanged(self.plotItem.vb, self._right_vb.XAxis)

    ## @brief Switch the Y axis back to pyqtgraph's automatic ranging.
    def enable_auto_range(self):
        self.enableAutoRange('y')

    ## @brief Fix the Y axis to an explicit range (disables auto-ranging as a side effect of
    ## pyqtgraph's setYRange(), same as before the split).
    def set_y_range(self, y_min: float, y_max: float):
        self.setYRange(y_min, y_max)

    ## @brief Current left-axis label — used to prefill the "Set Label..." dialog.
    def get_label(self) -> str:
        return self._y_label

    ## @brief Set the left-axis label explicitly (overrides the field-name default).
    def set_label(self, text: str):
        self._y_label = text
        self.setLabel('left', text)
