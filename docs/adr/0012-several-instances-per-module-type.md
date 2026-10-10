# 0012. Several instances per module type

- **Status:** Accepted
- **Date:** 2026-09-10 (Processors), 2026-09-14 (UI elements)

## Context

A module was identified by its Entry Point key, so each type existed at most once. The
diyPresso publishes several fields worth filtering (temperature, reservoir level, …), and each
needs its own filter with its own field and bounds. The first workaround registered the same
filter class under a second Entry Point key — a duplicate entry per field, decided at install
time.

## Decision

A module **instance** has its own key, separate from its **type**:

- The active instances are persisted as a list of `{key, type}` pairs
  (`processors/instances`, `ui_elements/instances`).
- `ModuleLoader.instantiate_instances()` resolves each pair's type via its Entry Point and
  tags the object with `_module_key` and `_module_type`.
- `ppc/config.py` holds bootstrap values **per type**: every new instance starts from them;
  afterwards each instance diverges through its own settings group (0008), keyed by its
  instance key.
- **PPC → Modules** lists the instances and offers "Add <type>…" (asks for a unique name) and
  "Remove…" (also deletes the instance's settings group, so a reused name doesn't inherit
  stale values).
- Connectors stay one instance per type; there is no use case for a second MQTT connection yet.

## Alternatives considered

- **One Entry Point key per instance** (the workaround). Every new field would need a change to
  `pyproject.toml` and a reinstall.
- **One filter handling several fields.** Mixes per-field state (window, bounds, outlier
  detection) in one object and complicates the one-field-per-output contract that Wiring
  relies on (0007).

## Consequences

- The number of filters, plots and boards is a runtime choice of the user.
- Display names for the "Add" actions come from a `display_name` class attribute, so internal
  keys don't leak into the menu.
- The Entry Point keys of the first two UI types, `plot_t_act` and `input_t_set`, still carry a
  field name from the single-instance era. They are type identifiers now; renaming them would
  invalidate persisted profiles.
- Connectors would need the same change before two connections of one protocol are possible.

## References

- `ppc/managers/module_loader.py` (`instantiate_instances()`),
  `ppc/managers/module_registry.py`, `ppc/platform/app_identity.py`
- `5199a35` (Processors), `b40d4ab` (UI elements)
- Related: 0006, 0008, 0013
