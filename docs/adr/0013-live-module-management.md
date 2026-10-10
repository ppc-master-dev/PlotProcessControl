# 0013. Modules are added and removed at runtime, no restart

- **Status:** Accepted
- **Date:** 2026-09-15

## Context

The **Modules** menu could add, remove and toggle modules, but every change was only written
to the settings; the running application did not react, and the menu said "Restart required".
For a tool that is reconfigured while a machine is running — add a filter for a field that
just appeared, add a second plot — a restart interrupts recording and display.

## Decision

Changes in the **Modules** menu take effect immediately:

- `ModuleRegistry` emits a signal for each change (`processorAdded`/`Removed`,
  `uiElementAdded`/`Removed`, `connectorToggled`) in addition to persisting it.
- `ModuleManager` reacts by calling `add_instance()`/`remove_instance()` on the responsible
  domain manager. These do exactly what the manager's constructor does at startup for one
  instance (instantiate via `ModuleLoader`, load settings, register), so there is one code path
  for "at startup" and "later".
- Where the change affects cross-domain connections, `Wiring` is reset and resolved again
  (0007).
- Menus, layouts and status bar follow: domain managers own persistent menus refreshed on each
  change; `MainWindow` places and removes widgets through signals.
- On removal, signal connections are disconnected explicitly instead of relying on garbage
  collection.

## Alternatives considered

- **Keep "restart required".** Simplest, but each change costs a restart during operation.

## Consequences

- No restart for any module change.
- Connectors are the simplest case: nothing is connected to an individual connector — all
  traffic goes through `ConnectorManager`'s aggregate signals and `send()`, so a toggled
  connector needs no re-wiring.
- Every change path now has a runtime variant that must be tested through the real
  `MainWindow`. A crash that only lived in `MainWindow`'s own connections (PySide6 cannot always
  connect a signal directly to an overloaded built-in Qt method) was missed by tests that
  stopped at `ModuleManager`; integration tests through the real window were added for it.

## References

- `ppc/managers/module_registry.py`, `ppc/managers/module_manager.py`, `main.py`
- `73d3eb0`; real-window integration tests in `045f62f`
- Related: 0006, 0007, 0012
