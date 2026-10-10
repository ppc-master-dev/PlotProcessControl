# 0009. pyright as a CI gate

- **Status:** Accepted
- **Date:** 2026-08-28 (blocking in CI since 2026-09-21)

## Context

PPC is plain Python with type hints, but nothing checked them — not the editor, not CI. A
real defect in `Wiring.resolve()` was found by reading the code: it connected a method that one
kind of UI element did not have, and would have crashed the moment such an element was
subscribed. Tests did not catch it because no test subscribed that kind of element.

## Decision

- **pyright** is the project's type checker, configured in `pyproject.toml`.
- It runs in CI on every push. Since the error count reached 0 it is a **blocking gate**: a
  type error fails the build.
- Third-party stub problems are suppressed **individually at the call site**
  (`# pyright: ignore[<rule>]`) with a one-line reason, never by a project-wide exemption.
- Where an interface is shared across classes, it is expressed in a form pyright can check
  (a base class or a `Protocol`, see 0011) instead of being duck-typed.

## Alternatives considered

- **mypy.** Not compared in practice; either would have closed the gap.
- **Advisory only** (report, don't fail). Tried first; findings that don't fail the build
  pile up and stop being read.

## Consequences

- Interface mismatches like the one above fail before they reach a test or a user.
- Every suppression is visible and explained at the place it applies.
- PySide6 and pyqtgraph stubs are imperfect; some code needs workarounds that exist only for
  the type checker (documented where they occur).
- Editor integration is not part of the decision. In the IDE used for development, the pyright
  language-server plugin proved unstable; the CLI and CI are the reference.

## References

- `pyproject.toml` (`[tool.pyright]`), `.github/workflows/ci.yml`
- Cleanup pass in `094500a`; gate made blocking in `6a77d41`
- Related: 0011
