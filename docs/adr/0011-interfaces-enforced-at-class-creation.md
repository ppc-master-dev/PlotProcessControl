# 0011. Interfaces are enforced at class creation, not with `abc.ABC`

- **Status:** Accepted
- **Date:** 2026-09-06

## Context

Each module role has methods a module must provide — a Connector `open()`, `close()` and
`open_config_dialog()`, a UI element `on_field_sample()`. Python's usual tool for this,
`abc.ABC` with `@abstractmethod`, uses the metaclass `ABCMeta`. Qt classes from PySide6 have
their own metaclass, and a class that is both a Qt object and an `ABC` fails with a metaclass
conflict.

The first workaround checked the methods in `Connector.__init__`, so a broken connector only
failed when it was first instantiated. A code comment claimed `__init_subclass__` could not
be used with PySide6; it was tested and found to work.

## Decision

- Role base classes (`Connector`, `Processor`, `UiElement`) check their required methods in
  **`__init_subclass__`**. A subclass that misses one raises `TypeError` when the class is
  defined — at import, before anything runs.
- Where the caller only needs a capability and the classes share no base (e.g. "something
  that produces a field"), a **`typing.Protocol`** describes it (`FieldProducer`), checked
  statically by pyright (0009).
- A role uses one mechanism. A Protocol that was introduced for UI elements was removed again
  once the `UiElement` base class covered the same contract.

## Alternatives considered

- **`abc.ABC`** — the metaclass conflict with PySide6.
- **Check in `__init__`** — the previous state; fails late, and only if the class is
  instantiated in a test.
- **Duck typing without any check** — the defect described in 0009 is what that leads to.

## Consequences

- A plugin that does not fulfil its role fails at import with a clear message.
- The check is a hand-written loop per base class, not a standard library feature; it checks
  that a method is overridden, not its signature (signatures are pyright's job).
- Renaming `connect()`/`disconnect()` to `open()`/`close()` was part of the same change:
  the old names collided with `QObject.connect()`/`disconnect()`.

## References

- `ppc/connectors/abc/connector.py`, `ppc/processors/abc/processor.py`,
  `ppc/ui/abc/ui_element.py`, `ppc/managers/processing_manager.py` (`FieldProducer`)
- `359449f` (Connector), `6a77d41` (`UiElement`)
- Related: 0009, 0015
