# 0008. Each module owns its settings group

- **Status:** Accepted
- **Date:** 2026-07-07 (UI elements since 2026-09-21)

## Context

Connector settings were read in `ConnectorManager` by checking the connector's name
(`if name == "MQTT" … elif name == "Serial"`), while each connector's config dialog wrote the
same keys on its own: one settings group, two uncoordinated places that read and wrote it. A
new connector would have needed a change in the manager. UI widgets had no settings of their
own — a renamed plot or a changed axis range was gone after a restart; only their subscriptions
were persisted, by `UiElementManager`.

## Decision

All settings live in one `QSettings` store. Inside it, **each module owns one group** and is
the only code that reads or writes it:

- Every module role (`Connector`, `Processor`, `UiElement`) has the same three hooks:
  `settings_group` (the module's key), `load_settings(s)` and `save_settings(s)`, with no-op
  defaults.
- Managers only loop: load every module's settings at startup, save on the module's
  `configChanged` signal. They never know a module's keys.
- Cross-module state — the active module list and the UI subscription table — is a concern of
  its own and lives in its own groups, owned by `ModuleRegistry` and `UiElementManager`.

## Alternatives considered

- **One file per module.** More moving parts, no isolation gain — `QSettings` groups already
  separate namespaces.
- **A versioned schema with an ordered migration chain** (`migrate_1_to_2()`, …). Discussed
  and deferred: building migration infrastructure before the first real schema break would be
  untested code with nothing to migrate.

## Consequences

- A new module persists its settings without any manager change, consistent with plugin
  discovery (0006).
- Removing a module instance also removes its group.
- There is no schema version. Format changes are migrated by hand inside the module's own
  `load_settings()` and removed again once no installed profile needs them.
- The subscription table refers to fields by name. A module that renames a field cannot
  migrate that alone — the subscriptions referring to it must change in the same step.

## References

- `ppc/connectors/abc/connector.py`, `ppc/processors/abc/processor.py`,
  `ppc/ui/abc/ui_element.py` (settings hooks), `ppc/platform/app_identity.py`
- Connectors in `c989147`; UI elements in `5a87831`
- Related: 0006, 0012
