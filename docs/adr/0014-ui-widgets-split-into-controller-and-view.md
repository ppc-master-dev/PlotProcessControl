# 0014. UI widgets are split into controller and view

- **Status:** Accepted
- **Date:** 2026-09-21

## Context

The plot and input widgets each were one class doing everything: buffering samples, running
watchdogs, building menus and dialogs, persisting settings — and drawing curves, axes and input
fields. The plot class had grown past what can be read in one go, and rendering details
(pyqtgraph view boxes, multiple axes) were interleaved with state handling. Testing the
rendering meant going through the whole widget.

## Decision

Each UI widget is a package with two classes:

- **Controller** (`QtPlotTemplate`, `QtInputTemplate`) — state and behavior: per-field buffers
  (`FieldBuffer`), watchdogs, menus and dialogs, settings, signals. It is the object the
  managers create and place, and the one that fulfils the `UiElement` contract.
- **View** (`PlotView`, `InputView`) — rendering only, with a small public surface
  (e.g. `allocate_curve()`, `update_curve()`, `reset()`; `show_setpoint()`, `submitted`).
  It does not know what a sample or a subscription is.

The controller composes its view as a child widget. Shared state logic that needs no Qt moved
into atomics (`FieldBuffer`, `axis_bounds`).

## Alternatives considered

- **Keep one class per widget.** No extra indirection, but the plot class kept growing with
  every axis feature.
- **Make the view the managed object** and give it a controller. The managers and the plugin
  contract talk to the behavior, not the drawing — so the controller is the natural entry point.

## Consequences

- The view is tested directly; the controller is tested with the real view or with its methods
  replaced.
- A view method must not reuse names that pyqtgraph's `PlotWidget` binds as instance attributes
  (`clear`, `setXRange`, `enableAutoRange`, …) — they would silently shadow the subclass method.
  The view's teardown is therefore called `reset()`.
- Moving modules to new paths requires a reinstall, since Entry Points point at the module path
  (see 0006).

## References

- `ppc/ui/widgets/plot/`, `ppc/ui/widgets/input/`, `ppc/ui/atomic/`
- `3756fbf` (`FieldBuffer`), `98576f8` (Input), `bbe9f9a` (Plot)
