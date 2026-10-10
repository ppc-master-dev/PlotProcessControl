# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Controller half of the Plot widget — buffering, watchdogs, menu/dialogs, signals.
## Composes PlotView for all rendering; see plot_view.py.

from PySide6.QtCore import QDateTime, QTimer, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMenu
from PySide6.QtGui import QAction
from ppc.contracts import FieldSample
from ppc.ui.atomic.field_buffer import FieldBuffer
from ppc.ui.widgets.menu_dialogs import prompt_new_name
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog
from ppc.ui.widgets.plot.plot_view import PlotView, MAX_CURVES
from ppc.ui.widgets.plot.axis_dialog import AxisMode, AxisSettings, AxisDialog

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
    configChanged = Signal()  ##< Emitted after name/per-field axis label/range change via the
    ## menu — ModuleManager reacts the same generic getattr() way, saving every UI element's
    ## settings (not just this one), same "just persist everything" approach Processor's
    ## configChanged already uses.

    ## @param name           Widget display name — shown as menu title, user-renameable at runtime.
    ## @param window_minutes Width of the visible time window in minutes — also how much history
    ##                       each field's buffer keeps, whatever its sample rate.
    ## @param buffer_size    Optional hard cap on samples per field, on top of the time window.
    ##                       None (default) bounds the buffer by the time window alone.
    def __init__(self, name: str = "Plotmenu",
                 window_minutes: int = 10, buffer_size: int | None = None):
        super().__init__()
        self._name = name
        window_sec = window_minutes * 60
        self._window_sec = window_sec
        self._buffer_size = buffer_size
        self._wiring = None  ##< Set post-construction via set_wiring() — gives "Subscribe to..."
        ## a live list of fields active Filters produce. None until then (e.g. in tests, or
        ## before ModuleManager finishes wiring), in which case the dialog offers only fields
        ## already being plotted.

        self._axes: dict[str, AxisSettings] = {}  ##< Y axis label/range per field, kept
        ## across re-subscribes and applied whenever that field's curve is (re)allocated.
        self._legacy_axis: AxisSettings | None = None  ##< Plot-wide label/range persisted
        ## before axes became per-field — it only ever applied to the left axis, so it is handed
        ## to whichever field allocates first, then dropped. See load_settings().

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
            self._buffers[field] = FieldBuffer(maxlen=self._buffer_size,
                                               max_age=self._window_sec)
            self._view.allocate_curve(field)
            self._apply_axis(field)
            self._start_watchdog(field)
        self._watchdogs[field].start()
        self._buffers[field].append(value, timestamp)
        self._view.update_curve(
            field, self._buffers[field].get_times(), self._buffers[field].get_values(), timestamp
        )
        if self._axes.get(field, AxisSettings()).mode == AxisMode.MEAN:
            self._apply_range(field)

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

    ## @brief Drop every field not in `fields`, then rebuild the view from the remaining
    ## buffers — still-subscribed fields keep their history across a subscription change.
    ## @note The view is reset completely rather than having single curves removed: which
    ## field owns the main (left) axis depends on allocation *order* ("first field gets the
    ## main axis"), which a partial removal would leave ambiguous. Kept fields are re-allocated
    ## in their current order, not the dialog's (alphabetical) one, so the left axis stays with
    ## its field as long as that field stays subscribed. Newly subscribed fields allocate
    ## lazily on their first sample, as before. Dropping unsubscribed fields at all mirrors
    ## QtDisplayBoard (found live there: an unsubscribed field stayed frozen otherwise).
    def _keep_only(self, fields: list[str]):
        for field in [f for f in self._buffers if f not in fields]:
            self._watchdogs.pop(field).stop()
            del self._buffers[field]
        self._view.reset()
        for field, buffer in self._buffers.items():
            times = buffer.get_times()
            self._view.allocate_curve(field)
            self._apply_axis(field)
            self._view.update_curve(field, times, buffer.get_values(), times[-1])

    ## @brief Return a fresh "Rename.../Subscribe to.../Axes..." QMenu reflecting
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

        act_axes = QAction("Axes...", menu)
        act_axes.triggered.connect(self._open_axis_dialog)

        menu.addAction(act_rename)
        menu.addAction(act_subscribe)
        menu.addSeparator()
        menu.addAction(act_axes)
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
        available = (self._wiring.get_available_filter_fields(self.accepted_samples)
                     if self._wiring is not None else [])
        items = sorted(set(available) | set(current))
        if not items:
            return
        dialog = MultiSelectDialog("Subscribe", "Fields:", items, current, parent=self,
                                   max_selected=MAX_CURVES)
        if not dialog.exec():
            return
        selected = dialog.get_selected()
        self._keep_only(selected)
        self.subscriptionChanged.emit(selected)

    ## @brief Apply a field's stored label and range to its axis — field name and auto unless
    ## set otherwise. The first field to allocate inherits a pending pre-per-field (legacy)
    ## setting, see load_settings().
    def _apply_axis(self, field: str):
        if self._legacy_axis is not None:
            legacy, self._legacy_axis = self._legacy_axis, None
            if field not in self._axes:
                self._axes[field] = legacy
            elif not self._axes[field].label:
                self._axes[field].label = legacy.label  # range already per field, label wasn't
        a = self._axes.get(field, AxisSettings())
        self._view.set_axis_label(field, a.label or field)
        self._apply_range(field)

    ## @brief Apply a field's range mode to its axis.
    ## @note Mean ± Δ centers on the mean of the samples currently buffered — the plot's visible
    ## time window — and is re-applied on every sample (see on_field_sample()); left as is while
    ## no real sample exists yet. Auto and Fixed are applied once, not per sample, so a manual
    ## pan/zoom on such an axis isn't undone by the next sample.
    def _apply_range(self, field: str):
        a = self._axes.get(field, AxisSettings())
        if a.mode == AxisMode.MEAN:
            mean = self._buffers[field].mean()
            if mean is not None:
                self._view.set_axis_range(field, False, mean - a.delta, mean + a.delta)
        else:
            self._view.set_axis_range(field, a.mode == AxisMode.AUTO, a.y_min, a.y_max)

    ## @brief Edit every plotted field's axis label and Y range in one table.
    ## @note Offers the fields currently plotted, not the subscription — a field's axis only
    ## exists once its first sample arrived.
    def _open_axis_dialog(self):
        fields = self.get_fields()
        if not fields:
            return
        dialog = AxisDialog({f: self._axes.get(f, AxisSettings()) for f in fields}, parent=self)
        if not dialog.exec():
            return
        for field, a in dialog.get_axes().items():
            self._axes[field] = a
            self._apply_axis(field)
        self.configChanged.emit()

    _LEGACY_KEYS = ("auto_range", "y_min", "y_max", "label")  ##< Plot-wide keys from before
    ## per-field axes — see load_settings().

    ## @brief Read name and per-field axis settings from this plot's QSettings group.
    ## @note Migration, two older formats:
    ## - "ranges/<field>/auto|y_min|y_max" (per-field ranges, label still plot-wide) is read
    ##   like "axes" when no "axes" group exists yet.
    ## - Plot-wide auto_range/y_min/y_max/label: always applied to the left axis, so kept as
    ##   _legacy_axis and handed to the first field that allocates — merged into that field's
    ##   per-field range if it already has one (only the label is taken over then).
    def load_settings(self, s) -> None:
        g = self.settings_group
        self._name = str(s.value(f"{g}/name", self._name))
        fields: list[str] = []
        for group in ("axes", "ranges"):
            s.beginGroup(f"{g}/{group}")
            fields = s.childGroups()
            s.endGroup()
            if fields:
                break
        for field in fields:
            key = f"{g}/{group}/{field}"
            self._axes[field] = AxisSettings(
                mode=self._load_mode(s, f"{key}/mode", f"{key}/auto"),
                y_min=float(str(s.value(f"{key}/y_min", 0.0))),
                y_max=float(str(s.value(f"{key}/y_max", 100.0))),
                label=str(s.value(f"{key}/label", "")),
                delta=float(str(s.value(f"{key}/delta", AxisSettings.delta))))
        # Present only until handed over — save_settings() drops them once _legacy_axis is None.
        if any(s.contains(f"{g}/{k}") for k in self._LEGACY_KEYS):
            self._legacy_axis = AxisSettings(
                mode=self._load_mode(s, None, f"{g}/auto_range"),
                y_min=float(str(s.value(f"{g}/y_min", 0.0))),
                y_max=float(str(s.value(f"{g}/y_max", 100.0))),
                label=str(s.value(f"{g}/label", "")))

    ## @brief Read a range mode, falling back to an older boolean auto key (True = Auto,
    ## False = Fixed) where no mode key exists; Auto if neither does or the value is unknown.
    @staticmethod
    def _load_mode(s, mode_key: str | None, auto_key: str) -> AxisMode:
        if mode_key is not None and s.contains(mode_key):
            try:
                return AxisMode(str(s.value(mode_key)))
            except ValueError:
                return AxisMode.AUTO
        auto = str(s.value(auto_key, True)).lower() in ("true", "1")
        return AxisMode.AUTO if auto else AxisMode.FIXED

    ## @brief Write name and per-field axis settings to this plot's QSettings group.
    ## @note The legacy plot-wide keys are only dropped once they have been handed to a field —
    ## saving before the first sample arrives must not lose them.
    def save_settings(self, s) -> None:
        g = self.settings_group
        s.setValue(f"{g}/name", self._name)
        s.remove(f"{g}/axes")
        s.remove(f"{g}/ranges")  # older per-field format, read once by load_settings()
        for field, a in self._axes.items():
            s.setValue(f"{g}/axes/{field}/mode", a.mode.value)
            s.setValue(f"{g}/axes/{field}/y_min", a.y_min)
            s.setValue(f"{g}/axes/{field}/y_max", a.y_max)
            s.setValue(f"{g}/axes/{field}/delta", a.delta)
            s.setValue(f"{g}/axes/{field}/label", a.label)
        if self._legacy_axis is None:
            for legacy_key in self._LEGACY_KEYS:
                s.remove(f"{g}/{legacy_key}")

    ## @brief Append a NaN sample to one field's curve, breaking its line to mark a data gap.
    ## @param field The field whose watchdog timed out — only this curve gets the gap.
    ## @note Assumes sender and receiver clocks are roughly in sync. The gap marker is stamped
    ## with this machine's wall clock, while samples carry the sender's timestamp whenever the
    ## Line Protocol message has one. With noticeable clock skew the marker lands out of order
    ## (the line runs backwards, the window jumps) and the buffer's time-window eviction is
    ## measured against the wrong clock. No good fix yet — the sender interval isn't known
    ## reliably enough to stamp the marker at "last sample + interval" instead.
    def _inject_nan(self, field: str):
        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        self._buffers[field].append(float('nan'), now)
        self._view.update_curve(
            field, self._buffers[field].get_times(), self._buffers[field].get_values(), now
        )
