# 0006. Module discovery via Python Entry Points

- **Status:** Accepted
- **Date:** 2026-06-12

## Context

Connectors and Processors were imported and constructed by hand in their managers. Adding a
module meant editing the manager, and every installation loaded every module, whether it was
needed or not. PPC is meant to be extended for other devices and processing steps — ideally by
someone who does not change PPC's own code.

## Decision

Modules register themselves as **Python Entry Points** in `pyproject.toml`, one group per
role:

```toml
[project.entry-points."ppc.connectors"]
mqtt = "ppc.connectors.mqtt.mqtt_connector:MqttConnector"

[project.entry-points."ppc.processors"]
data_filter = "ppc.processors.filter.qt_data_filter:QtDataFilter"

[project.entry-points."ppc.ui_elements"]
plot_t_act = "ppc.ui.widgets.plot.plot_controller:QtPlotTemplate"
```

- `ModuleLoader` (Qt-free) discovers them with `importlib.metadata.entry_points()` and
  instantiates only the active subset, passing constructor arguments from `ppc/config.py`.
- The active selection lives in the settings. On the first start a setup dialog lists every
  discovered module; the choice can be changed later via **PPC → Modules**.
- The managers no longer import concrete module classes.
- UI elements joined on 2026-06-25 with their own group `ppc.ui_elements`; before that only
  Connectors and Processors were discovered this way.

## Alternatives considered

- **Central registry** — a dict of names to classes inside PPC. Simple, but every new module
  still requires a change to PPC.
- **Self-registration via `__init_subclass__`** — classes register on import. Works only for
  modules that are already imported, so it still needs a list of modules to import; it moves
  the problem instead of solving it.

Entry Points are the standard plugin mechanism of the Python packaging ecosystem: a third-party
package can add a module just by declaring an entry point in its own `pyproject.toml`.

## Consequences

- A new module needs no change to PPC's managers — a third-party package can provide one.
- The installed package metadata, not the source tree, is the source of truth. After changing
  an entry point, the package must be reinstalled (`pip install -e .` or `python startup.py`);
  a source checkout alone does not pick up the change.
- An entry point is code loaded from outside PPC's control. Since 2026-09-30 each class's
  declared contract is checked against its group before it is used (see 0015).
- A key in the settings that no longer resolves to an entry point is logged and skipped, not
  treated as an error — e.g. after the Serial connector was withheld (see 0019).
- Changes to the selection first required a restart; since 2026-09-15 modules are added and
  removed at runtime (see 0013).

## References

- `pyproject.toml` (`[project.entry-points.*]`), `ppc/managers/module_loader.py`,
  `ppc/managers/module_registry.py`
- Introduced in `86dbd4f`
- [Python packaging: entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/)
