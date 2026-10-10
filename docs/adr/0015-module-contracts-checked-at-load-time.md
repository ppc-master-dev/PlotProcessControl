# 0015. Module contracts are checked at load time

- **Status:** Accepted
- **Date:** 2026-09-30

## Context

Every module declares which data shape it consumes and produces (`input_type`,
`output_type`, see 0003), plus a `capability` (`in`/`out`/`inout`). None of these were read
anywhere. The managers wire modules by their Entry Point group, so a plugin registered as a
processor but declaring a different shape would have been loaded and fed data it never agreed
to. The contracts module's own documentation claimed a check that did not exist.

## Decision

- `ModuleLoader.available()` compares each class's `input_type`/`output_type` with what its
  group expects (`_GROUP_CONTRACTS`) and skips mismatches with a warning. This one gate sits
  in front of instantiation, the module setup dialog and the first-run defaults.

  | Group | accepted `input_type` | accepted `output_type` |
  |---|---|---|
  | `ppc.connectors` | `SetPoint`, none | `ContractDict` |
  | `ppc.processors` | `ContractDict` | `FieldSample`, `TextSample`, none |
  | `ppc.ui_elements` | `FieldSample`, none | `SetPoint`, none |

- `capability` was removed: it follows completely from the two types, a second source for the
  same fact.
- Attributes are read with a default (`getattr`), because this is the boundary to code PPC does
  not control. Atomics declare no contract; they are not plugins.

## Alternatives considered

- **Keep the declarations as documentation only.** That is what made the documentation wrong.
- **Check at wiring time.** Too late — the module would already be instantiated and visible in
  menus.

## Consequences

- A misdeclared plugin never loads; the warning names the class and the expected shapes.
- A test pins that every shipped Entry Point passes its own group's contract.
- The check covers shapes, not behavior; a module can still declare correctly and emit
  something else.

## References

- `ppc/managers/module_loader.py`, `ppc/contracts.py`
- `664b3ad`
- Related: 0003, 0006, 0011
