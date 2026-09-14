# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Scrolling time-series plot widget based on pyqtgraph.

from collections import deque
from PySide6.QtCore import QDateTime, QEvent, QTimer, Signal
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtGui import QAction
from ppc.contracts import FieldSample
from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog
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

## @defgroup ui UI Elements
## @brief How UI widgets are built: QtPlotTemplate and QtInputTemplate are discovered via Entry Points
## ("ppc.ui_elements") and managed by UiElementManager, mirroring the Connector/Processor pattern.

## @brief Scrolling time-series plot widget. Displays one curve per field over a rolling time window.
## Curves are allocated lazily on the first replot() call for a given field — the widget is
## field-agnostic at construction time. Field set grows as data arrives; instance identity
## (name) is fully decoupled from which fields end up being displayed.
## @note Two Y scales, not N: the first field to arrive owns the main ViewBox and left axis
## (unchanged from before); every field after that shares one secondary ViewBox and right
## axis, X-linked to the main one (pyqtgraph's standard multi-axis recipe — PlotItem only has
## four fixed axis slots, so a true one-axis-per-field scheme would need manually laying out
## extra AxisItems in additional GraphicsLayout columns). Right for the two-field case this
## widget actually serves (e.g. t_act °C vs. r_lvl %); revisit if a third independently-scaled
## field ever shows up.
## @ingroup ui
class QtPlotTemplate(pg.PlotWidget):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample().
    output_type  = None         ##< Pure display sink — no output signal.
    capability   = "in"
    display_name = "Plot"       ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("plot_t_act") stays internal/technical.

    subscriptionChanged = Signal(list)  ##< Emitted with the new field list when changed via
    ## the "Subscribe to..." dialog — same contract as QtDisplayBoard's; ModuleManager reacts
    ## generically (_wire()'s getattr(w, 'subscriptionChanged', None) already covers any UI
    ## element that has it, Plot included, with no ModuleManager change needed).

    ## @param name           Widget display name — shown as menu title, user-renameable at runtime.
    ## @param window_minutes Width of the visible time window in minutes.
    ## @param buffer_size    Samples to keep per field. Defaults to window_minutes * 60 (1 Hz assumption).
    def __init__(self, name: str = "Plotmenu",
                 window_minutes: int = 10, buffer_size: int | None = None):
        super().__init__()
        self._plot_name  = name
        self._window_sec = window_minutes * 60
        self._buffer_size = buffer_size if buffer_size is not None else self._window_sec
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Subscribe to..."
        ## a live list of fields active Filters produce. None until then (e.g. in tests, or
        ## before ModuleManager finishes wiring), in which case the dialog offers only fields
        ## already being plotted.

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

        self._right_vb: ViewBox | None = None  ##< Created lazily on the second distinct
        ## field (see _ensure_right_axis()); every field after the first shares this one.
        self._right_label = ""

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

    ## @brief Give this widget a reference to Wiring, for "Subscribe to..." to offer a live
    ## selection of fields active Filters produce, not just what's already plotted.
    ## @note Setter, not a constructor param — ModuleLoader.instantiate() builds this instance
    ## from Entry Points before Wiring exists; ModuleManager calls this once, right after.
    def set_wiring(self, wiring):
        self._wiring = wiring

    def _allocate_curve(self, field: str):
        color = _COLORS[len(self._curves) % len(_COLORS)]
        self._time_buffers[field]  = deque(maxlen=self._buffer_size)
        self._value_buffers[field] = deque(maxlen=self._buffer_size)

        if not self._curves:
            # First field: unchanged behavior — main ViewBox, left axis.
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

        ## @note OT-security relevant: surfaces silent data loss on THIS field (e.g. a stalled
        ## connector that never fires statusChanged) as a visible gap instead of a flatline that
        ## looks like valid data. One watchdog per field — a live field on the same widget must
        ## not mask another field going silent (see T088, which made one widget multi-field).
        watchdog = QTimer(self)
        watchdog.setInterval(10_000)
        watchdog.timeout.connect(lambda f=field: self._inject_nan(f))
        watchdog.start()
        self._watchdogs[field] = watchdog

    ## @brief Remove every curve, watchdog and right-axis allocation — mirrors QtDisplayBoard's
    ## full reset on subscription change (found live there: an unsubscribed field stayed frozen
    ## otherwise). Curves for fields that remain subscribed re-accumulate from their next
    ## sample; history prior to the change is lost, same trade-off QtDisplayBoard already
    ## accepts. A partial removal (keep still-subscribed curves, drop the rest) was considered
    ## and rejected — the main-vs-right axis ownership depends on allocation *order*
    ## ("first field gets the main axis"), which a partial removal would leave ambiguous.
    ## @note Disconnects sigResized before dropping _right_vb — _ensure_right_axis() reconnects
    ## it unconditionally on next use; without disconnecting first, a second subscribe cycle
    ## would leave _sync_right_view() connected twice, tripling on a third, etc.
    def _clear_plot(self):
        for watchdog in self._watchdogs.values():
            watchdog.stop()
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
        self._time_buffers.clear()
        self._value_buffers.clear()
        self._curves.clear()
        self._watchdogs.clear()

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

    ## @brief Return the "Rename.../Auto Range/Set Range.../Set Label..." QMenu built at
    ## construction time.
    def get_menu(self) -> QMenu:
        return self._menu

    def _build_menu(self) -> QMenu:
        menu = QMenu(self._plot_name, self)

        act_rename = QAction("Rename...", menu)
        act_rename.triggered.connect(self._open_rename_dialog)

        act_subscribe = QAction("Subscribe to...", menu)
        act_subscribe.triggered.connect(self._open_subscribe_dialog)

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
        menu.addAction(act_subscribe)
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

    ## @brief Prompt for the set of fields to plot, from a checklist of fields active Filters
    ## produce (Wiring.get_available_filter_fields()) plus whatever is already plotted — the
    ## latter guarantees a currently-plotted field stays selectable even if it briefly drops
    ## out of the live Filter list (e.g. mid-reconfigure elsewhere).
    def _open_subscribe_dialog(self):
        current = self.get_fields()
        available = self._wiring.get_available_filter_fields() if self._wiring is not None else []
        items = sorted(set(available) | set(current))
        if not items:
            return
        dialog = MultiSelectDialog("Subscribe", "Fields:", items, current, parent=self)
        if not dialog.exec():
            return
        self._clear_plot()
        self.subscriptionChanged.emit(dialog.get_selected())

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
