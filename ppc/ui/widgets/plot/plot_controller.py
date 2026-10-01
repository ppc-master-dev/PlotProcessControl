# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Controller half of the Plot widget — buffering, watchdogs, menu/dialogs, signals.
## Composes PlotView for all rendering; see plot_view.py.

from PySide6.QtCore import QDateTime, QTimer, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMenu, QInputDialog
from PySide6.QtGui import QAction
from ppc.contracts import FieldSample
from ppc.ui.atomic.field_buffer import FieldBuffer
from ppc.ui.widgets.menu_dialogs import prompt_new_name
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog
from ppc.ui.widgets.plot.plot_view import PlotView, MAX_CURVES
from ppc.ui.widgets.plot.axis_range_dialog import AxisRange, AxisRangeDialog

## @defgroup ui UI Elements
## @brief How UI widgets are built: QtPlotTemplate and QtInputTemplate are discovered via Entry Points
## ("ppc.ui_elements") and managed by UiElementManager, mirroring the Connector/Processor pattern.

## @brief Field-agnostic at construction time; field set grows as data arrives. Owns per-field
## sample buffering and stale-data watchdogs; delegates all pyqtgraph rendering to PlotView.
## Instance identity (name) is fully decoupled from which fields end up being displayed.
## @ingroup ui
class QtPlotTemplate(QWidget, UiElement):

    input_type   = FieldSample  ##< Consumes (field, timestamp, value) via on_field_sample().
    output_type  = None         ##< Pure display sink — no output signal.
    display_name = "Plot"       ##< Human-readable label for ModuleRegistry's "Add ..." menu
    ## action — the Entry Point key ("plot_t_act") stays internal/technical.

    subscriptionChanged = Signal(list)  ##< Emitted with the new field list when changed via
    ## the "Subscribe to..." dialog — same contract as QtDisplayBoard's; ModuleManager reacts
    ## generically (_wire()'s getattr(w, 'subscriptionChanged', None) already covers any UI
    ## element that has it, Plot included, with no ModuleManager change needed).
    configChanged = Signal()  ##< Emitted after name/per-field Y range/label change via the
    ## menu — ModuleManager reacts the same generic getattr() way, saving every UI element's
    ## settings (not just this one), same "just persist everything" approach Processor's
    ## configChanged already uses.

    ## @param name           Widget display name — shown as menu title, user-renameable at runtime.
    ## @param window_minutes Width of the visible time window in minutes.
    ## @param buffer_size    Samples to keep per field. Defaults to window_minutes * 60 (1 Hz assumption).
    def __init__(self, name: str = "Plotmenu",
                 window_minutes: int = 10, buffer_size: int | None = None):
        super().__init__()
        self._name = name
        window_sec = window_minutes * 60
        self._buffer_size = buffer_size if buffer_size is not None else window_sec
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Subscribe to..."
        ## a live list of fields active Filters produce. None until then (e.g. in tests, or
        ## before ModuleManager finishes wiring), in which case the dialog offers only fields
        ## already being plotted.

        self._ranges: dict[str, AxisRange] = {}  ##< Y range per field, kept across
        ## re-subscribes and applied whenever that field's curve is (re)allocated.
        self._legacy_range: AxisRange | None = None  ##< Plot-wide range persisted before
        ## ranges became per-field — it only ever applied to the left axis, so it is handed to
        ## whichever field allocates first, then dropped. See load_settings().

        self._buffers: dict[str, FieldBuffer] = {}
        self._watchdogs: dict[str, QTimer] = {}  ##< One per field — see _start_watchdog().

        self._view = PlotView(window_sec)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)
        self.setLayout(layout)
        self.setSizePolicy(self._view.sizePolicy())  ##< Match pyqtgraph's own default (expanding)
        ## instead of QWidget's Preferred/Preferred — otherwise the wrapper would constrain the
        ## plot's growth in MainWindow's layout even though the view itself wants to expand.

    ## @brief Receive a field sample, allocating a new curve on first encounter of a field.
    ## @param field     Field name — curve is created lazily if not yet seen.
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value to plot.
    def on_field_sample(self, field: str, timestamp: float, value: float):
        if field not in self._buffers:
            self._buffers[field] = FieldBuffer(maxlen=self._buffer_size)
            self._view.allocate_curve(field)
            self._apply_range(field)
            self._start_watchdog(field)
        self._watchdogs[field].start()
        self._buffers[field].append(value, timestamp)
        self._view.update_curve(
            field, self._buffers[field].get_times(), self._buffers[field].get_values(), timestamp
        )

    ## @brief Return the fields currently displayed (grows as new fields arrive via on_field_sample()).
    def get_fields(self) -> list[str]:
        return list(self._buffers.keys())

    ## @brief Give this widget a reference to Wiring, for "Subscribe to..." to offer a live
    ## selection of fields active Filters produce, not just what's already plotted.
    ## @note Setter, not a constructor param — ModuleLoader.instantiate() builds this instance
    ## from Entry Points before Wiring exists; ModuleManager calls this once, right after.
    def set_wiring(self, wiring):
        self._wiring = wiring

    ## @note OT-security relevant: surfaces silent data loss on THIS field (e.g. a stalled
    ## connector that never fires statusChanged) as a visible gap instead of a flatline that
    ## looks like valid data. One watchdog per field — a live field on the same widget must
    ## not mask another field going silent (see T088, which made one widget multi-field).
    def _start_watchdog(self, field: str):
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
    def _clear_plot(self):
        for watchdog in self._watchdogs.values():
            watchdog.stop()
        self._view.reset()
        self._buffers.clear()
        self._watchdogs.clear()

    ## @brief Return a fresh "Rename.../Subscribe to.../Set Range.../Set Label..." QMenu reflecting
    ## current state. Rebuilt on every call, not cached — UiElementManager calls this again on
    ## any live add/remove (see UiElementManager._refresh_menu()), same convention as
    ## QtDataFilter/Connector; a rename just updates self._name, the next build picks it up.
    def get_menu(self) -> QMenu:
        return self._build_menu()

    def _build_menu(self) -> QMenu:
        menu = QMenu(self._name, self)

        act_rename = QAction("Rename...", menu)
        act_rename.triggered.connect(self._open_rename_dialog)

        act_subscribe = QAction("Subscribe to...", menu)
        act_subscribe.triggered.connect(self._open_subscribe_dialog)

        act_range = QAction("Set Range...", menu)
        act_range.triggered.connect(self._open_range_dialog)

        act_label = QAction("Set Label...", menu)
        act_label.triggered.connect(self._open_label_dialog)

        menu.addAction(act_rename)
        menu.addAction(act_subscribe)
        menu.addSeparator()
        menu.addAction(act_range)
        menu.addSeparator()
        menu.addAction(act_label)
        return menu

    def _open_rename_dialog(self):
        text = prompt_new_name(self, self._name)
        if text:
            self._name = text
            self.configChanged.emit()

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
        dialog = MultiSelectDialog("Subscribe", "Fields:", items, current, parent=self,
                                   max_selected=MAX_CURVES)
        if not dialog.exec():
            return
        self._clear_plot()
        self.subscriptionChanged.emit(dialog.get_selected())

    ## @brief Apply a field's stored Y range to its axis — auto unless set otherwise. The first
    ## field to allocate inherits a pending pre-per-field (legacy) range, see load_settings().
    def _apply_range(self, field: str):
        if field not in self._ranges and self._legacy_range is not None:
            self._ranges[field] = self._legacy_range
            self._legacy_range = None
        r = self._ranges.get(field, AxisRange())
        self._view.set_axis_range(field, r.auto, r.y_min, r.y_max)

    ## @brief Edit every plotted field's Y range in one table — auto, or fixed Min/Max.
    ## @note Offers the fields currently plotted, not the subscription — a field's axis only
    ## exists once its first sample arrived.
    def _open_range_dialog(self):
        fields = self.get_fields()
        if not fields:
            return
        dialog = AxisRangeDialog({f: self._ranges.get(f, AxisRange()) for f in fields}, parent=self)
        if not dialog.exec():
            return
        for field, r in dialog.get_ranges().items():
            self._ranges[field] = r
            self._apply_range(field)
        self.configChanged.emit()

    def _open_label_dialog(self):
        text, ok = QInputDialog.getText(self, "Y Label", "Label:", text=self._view.get_label())
        if ok and text:
            self._view.set_label(text)
            self.configChanged.emit()

    ## @brief Read name/per-field Y ranges/label from this plot's QSettings group and apply them.
    ## @note Label read with the view's current label as fallback rather than "" — an empty
    ## persisted value must not overwrite the field-name default PlotView.allocate_curve() sets
    ## once the first sample arrives (this runs before any sample has, so nothing to clobber
    ## yet in practice, but the guard makes the intent explicit either way).
    ## @note Migration: an install from before per-field ranges has one plot-wide
    ## auto_range/y_min/y_max and no "ranges" group. That range is kept as _legacy_range and
    ## handed to the first field that allocates — the left axis it always applied to.
    def load_settings(self, s) -> None:
        g = self.settings_group
        self._name = str(s.value(f"{g}/name", self._name))
        s.beginGroup(f"{g}/ranges")
        fields = s.childGroups()
        s.endGroup()
        for field in fields:
            key = f"{g}/ranges/{field}"
            self._ranges[field] = AxisRange(
                auto=str(s.value(f"{key}/auto", True)).lower() in ("true", "1"),
                y_min=float(str(s.value(f"{key}/y_min", 0.0))),
                y_max=float(str(s.value(f"{key}/y_max", 100.0))))
        if not fields and s.contains(f"{g}/auto_range"):
            self._legacy_range = AxisRange(
                auto=str(s.value(f"{g}/auto_range")).lower() in ("true", "1"),
                y_min=float(str(s.value(f"{g}/y_min", 0.0))),
                y_max=float(str(s.value(f"{g}/y_max", 100.0))))
        label = str(s.value(f"{g}/label", self._view.get_label()))
        if label:
            self._view.set_label(label)

    ## @brief Write current name/per-field Y ranges/label to this plot's QSettings group.
    ## @note The legacy plot-wide keys are only dropped once their range has been handed to a
    ## field — saving before the first sample arrives must not lose it.
    def save_settings(self, s) -> None:
        g = self.settings_group
        s.setValue(f"{g}/name", self._name)
        s.remove(f"{g}/ranges")
        for field, r in self._ranges.items():
            s.setValue(f"{g}/ranges/{field}/auto", r.auto)
            s.setValue(f"{g}/ranges/{field}/y_min", r.y_min)
            s.setValue(f"{g}/ranges/{field}/y_max", r.y_max)
        if self._legacy_range is None:
            for legacy_key in ("auto_range", "y_min", "y_max"):
                s.remove(f"{g}/{legacy_key}")
        s.setValue(f"{g}/label", self._view.get_label())

    ## @brief Append a NaN sample to one field's curve, breaking its line to mark a data gap.
    ## @param field The field whose watchdog timed out — only this curve gets the gap.
    def _inject_nan(self, field: str):
        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        self._buffers[field].append(float('nan'), now)
        self._view.update_curve(
            field, self._buffers[field].get_times(), self._buffers[field].get_values(), now
        )
