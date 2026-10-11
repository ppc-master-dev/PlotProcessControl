# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Pure-rendering half of the Plot widget — pyqtgraph curves, axes, dual-axis layout.
## No buffering, no watchdogs, no menu; see plot_controller.py for that.

from typing import cast

from PySide6.QtCore import QDateTime, QEvent
from PySide6.QtWidgets import QGraphicsGridLayout
import pyqtgraph as pg
## @note Stub-resolution workaround, not a real dependency change: pyqtgraph's own type stubs
## resolve `pg.ViewBox` ambiguously against the identically-named submodule it lives in,
## which pyright then treats as Unknown/None and cascades into false "optional member access"
## errors on every attribute touched through it. The concrete class path sidesteps that —
## same class, same object, at runtime `pg.ViewBox is ViewBox` is True.
from pyqtgraph.graphicsItems.ViewBox.ViewBox import ViewBox
from ppc.ui.atomic.axis_bounds import padded_bounds

_COLORS = [
    (220,  50,  50),
    ( 50, 120, 220),
    ( 50, 180,  80),
    (200, 150,  30),
]
MAX_CURVES = len(_COLORS)  ##< Curves beyond this would repeat a color — the subscribe dialog caps here.


AXIS_GAP_PX = 8  ##< Horizontal gap between neighboring right axes.


## @brief RGB tuple as "#rrggbb".
def _hex(color: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


## @brief Scrolling time-series plot rendering. Displays one curve per field over a rolling
## time window. Curves are allocated lazily via allocate_curve() — this class has no opinion
## on when that happens, the controller decides based on its own buffer/subscription state.
## @note One Y scale per field: the first field to arrive owns the main ViewBox and left axis;
## every field after that gets its own ViewBox, X-linked to the main one, and its own right
## axis (pyqtgraph's multi-axis recipe — the second field reuses PlotItem's built-in right
## axis slot, further ones get extra AxisItems in additional layout columns to its right).
## Each axis is drawn in its curve's color, so value scale and curve pair up at a glance.
## Bounded by MAX_CURVES: at most one left plus three right axes.
## @ingroup ui
class PlotView(pg.PlotWidget):

    ## @param window_sec Width of the visible time window, in seconds.
    def __init__(self, window_sec: int):
        super().__init__()
        self._window_sec = window_sec
        self._axis_of: dict[str, tuple[pg.AxisItem, tuple[int, int, int]]] = {}  ##< Each
        ## field's Y axis and its curve color — keeps a relabelled axis in its curve's color.

        self.setBackground('w')
        self.setStyleSheet("border: 1px solid #888888; border-radius: 4px;")
        self.addLegend()

        self._date_axis = pg.DateAxisItem()
        self._date_axis.setLabel(self.tr('Time'))
        self.setAxisItems({'bottom': self._date_axis})
        self.enableAutoRange('y')
        self.disableAutoRange('x')

        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        # pyright resolves setXRange() against a stub overload that pre-fills `padding`,
        # flagging this explicit one as a duplicate — false positive, verified at runtime
        # (pyqtgraph's real setXRange() takes padding as a normal keyword argument).
        self.setXRange(now - self._window_sec, now, padding=0)  # pyright: ignore[reportCallIssue]

        self._curves: dict[str, pg.PlotDataItem] = {}
        self._extra_axes: list[tuple[ViewBox, pg.AxisItem]] = []  ##< One (ViewBox, right
        ## axis) per field after the first, in allocation order — see _add_axis().




    # ── Language ──────────────────────────────────────────────────────────────

    ## @brief Retranslates the time axis label on runtime language change.
    def changeEvent(self, event):
        if event.type() == QEvent.Type.LanguageChange:
            self._date_axis.setLabel(self.tr('Time'))
        super().changeEvent(event)




    # ── Curves ────────────────────────────────────────────────────────────────

    ## @brief Return the fields currently rendered (grows as allocate_curve() is called).
    def get_fields(self) -> list[str]:
        return list(self._curves.keys())


    ## @brief Allocate a new curve for a field not yet seen. No-op guard is the caller's job —
    ## calling this twice for the same field creates a second, orphaned curve.
    def allocate_curve(self, field: str):
        color = _COLORS[len(self._curves) % len(_COLORS)]
        pen = pg.mkPen(color=color, width=2)

        if not self._curves:
            # First field: main ViewBox, left axis.
            self._curves[field] = self.plot([], [], pen=pen, name=field)
            self._color_axis(self.getAxis('left'), color)
            self._axis_of[field] = (self.getAxis('left'), color)
            self.set_axis_label(field, field)
            return

        vb = self._add_axis(field, color)
        curve = pg.PlotDataItem([], [], pen=pen, name=field)
        vb.addItem(curve)
        if self.plotItem is not None and self.plotItem.legend is not None:
            self.plotItem.legend.addItem(curve, field)
        self._curves[field] = curve


    ## @brief Push new (times, values) into a field's curve and roll the visible window to `now`.
    def update_curve(self, field: str, times: list, values: list, now: float):
        self._curves[field].setData(times, values)
        self.setXRange(now - self._window_sec, now, padding=0)  # pyright: ignore[reportCallIssue]


    ## @brief Remove every curve and every extra axis. Buffers/watchdogs are the
    ## controller's own state — this only tears down what this view itself owns.
    ## @note Named reset(), not clear() — pg.PlotWidget.__init__() binds 'clear' (among other
    ## names) as an *instance* attribute pointing at self.plotItem.clear (setattr(self, 'clear',
    ## ...)), which would silently shadow a same-named subclass method since instance
    ## attributes win over class methods in Python's lookup. A method literally named clear()
    ## here would never run — it'd resolve to plotItem.clear() instead.
    ## @note Disconnects sigResized before dropping the extra ViewBoxes — _add_axis() connects
    ## it again for the next first extra axis; without disconnecting first, a second subscribe
    ## cycle would leave _sync_extra_views() connected twice, tripling on a third, etc.
    def reset(self):
        if self.plotItem is not None:
            self.plotItem.clear()
            if self.plotItem.legend is not None:
                self.plotItem.legend.clear()
        if self._extra_axes:
            assert self.plotItem is not None and self.plotItem.vb is not None
            self.plotItem.vb.sigResized.disconnect(self._sync_extra_views)
            for i, (vb, axis) in enumerate(self._extra_axes):
                vb.clear()
                self.scene().removeItem(vb)
                if i > 0:  # extra column — the built-in right axis (i == 0) stays, just hidden
                    self._grid().removeItem(axis)
                    self.scene().removeItem(axis)
            self._extra_axes.clear()
            self.showAxis('right', False)
        left = self.getAxis('left')
        left.setPen()      # no args: back to pyqtgraph's default foreground
        left.setTextPen()
        left.setLabel("")
        self._axis_of.clear()
        self._curves.clear()




    # ── Axes ──────────────────────────────────────────────────────────────────

    ## @brief Create a ViewBox and right axis for one more field, colored like its curve.
    ## The first extra field takes PlotItem's built-in right axis; later ones get a new
    ## AxisItem in the next layout column to the right (row 2 is the ViewBox row, column 2
    ## the built-in right axis slot).
    ## @note self.showAxis()/self.getAxis()/self.scene() go through self directly — PlotWidget's
    ## __getattr__ forwards any *callable* attribute it doesn't itself define to self.plotItem
    ## at runtime. `vb`/`layout` are plain attributes, not methods, so that forwarding doesn't
    ## apply to them — self.plotItem.vb/.layout are used instead, with an assert: the stub
    ## types self.plotItem as PlotItem | None (it's briefly None before __init__ constructs it),
    ## but by the time any widget method runs it's always set.
    def _add_axis(self, field: str, color: tuple[int, int, int]) -> ViewBox:
        assert self.plotItem is not None and self.plotItem.vb is not None
        if not self._extra_axes:
            self.showAxis('right')
            axis = self.getAxis('right')
            self.plotItem.vb.sigResized.connect(self._sync_extra_views)
        else:
            axis = pg.AxisItem('right')
            column = 2 + len(self._extra_axes)
            self._grid().addItem(axis, 2, column)
            # Gap after the previous axis — its rotated label otherwise touches this axis line.
            self._grid().setColumnSpacing(column - 1, AXIS_GAP_PX)
        vb = ViewBox()
        self.scene().addItem(vb)
        axis.linkToView(vb)
        vb.setXLink(self.plotItem.vb)
        vb.enableAutoRange(ViewBox.YAxis)
        self._color_axis(axis, color)
        self._axis_of[field] = (axis, color)
        self.set_axis_label(field, field)
        self._extra_axes.append((vb, axis))
        self._sync_extra_views()
        return vb


    ## @brief PlotItem's grid layout (axes, ViewBox, title).
    ## @note The stub resolves `plotItem.layout` to QGraphicsWidget.layout() — a method — but
    ## PlotItem.__init__() overwrites it with a QGraphicsGridLayout instance attribute.
    def _grid(self) -> QGraphicsGridLayout:
        assert self.plotItem is not None
        return cast(QGraphicsGridLayout, self.plotItem.layout)


    ## @brief Draw an axis line and its tick labels in the given color.
    @staticmethod
    def _color_axis(axis: pg.AxisItem, color: tuple[int, int, int]):
        axis.setPen(pg.mkPen(color=color))
        axis.setTextPen(pg.mkPen(color=color))


    ## @brief Keep every extra ViewBox's screen geometry matched to the main one — pyqtgraph
    ## doesn't do this automatically for a manually added ViewBox, so without this their
    ## curves drift out of alignment with the main plot on any resize.
    def _sync_extra_views(self):
        assert self.plotItem is not None and self.plotItem.vb is not None
        for vb, _ in self._extra_axes:
            vb.setGeometry(self.plotItem.vb.sceneBoundingRect())
            vb.linkedViewChanged(self.plotItem.vb, vb.XAxis)


    ## @brief Auto-range one field's Y axis, or fix it to [y_min, y_max] plus a small rounded
    ## margin (see padded_bounds()) — pyqtgraph's own padding is replaced, not added to.
    ## @note Goes through the field's own ViewBox — the main one for the first field, its extra
    ## one otherwise — so each axis scales independently.
    def set_axis_range(self, field: str, auto: bool, y_min: float, y_max: float):
        vb = self._curves[field].getViewBox()
        assert vb is not None  # every allocated curve was added to a ViewBox in allocate_curve()
        if auto:
            vb.enableAutoRange(axis=ViewBox.YAxis)
        else:
            vb.setYRange(*padded_bounds(y_min, y_max), padding=0)


    ## @brief Label one field's Y axis, in its curve's color, and its legend entry.
    def set_axis_label(self, field: str, text: str):
        axis, color = self._axis_of[field]
        axis.setLabel(text, color=_hex(color))
        # No curve yet while _add_axis() labels a fresh axis — its legend entry, added along
        # with the curve, starts out with the field name anyway.
        curve = self._curves.get(field)
        if curve is not None and self.plotItem is not None and self.plotItem.legend is not None:
            entry = self.plotItem.legend.getLabel(curve)
            if entry is not None:
                entry.setText(text)
