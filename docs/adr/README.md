# Architecture Decision Records

Each record documents one architectural decision of Plot, Process & Control: the problem
it answered, what was decided, what was considered instead, and what follows from it.
Records are written once and not rewritten later — when a decision changes, a new record
supersedes the old one and both stay.

Records 0001–0019 were written together on 2026-10-10, after the fact, from the development
log and the git history; the date in each record is the date of the decision, not of the
writing. A record covering a decision made in steps gives each step's date.

The day-to-day development history behind these records is in the git log.

## Format

```markdown
# NNNN. Title in the imperative or as a statement

- **Status:** Proposed | Accepted | Superseded by NNNN | Deprecated
- **Date:** YYYY-MM-DD (when the decision was made)

## Context
The forces at play: the problem, constraints, what existed before.

## Decision
What was decided, stated so that it can be checked against the code.

## Alternatives considered
What else was on the table and why it lost. Omitted if there was no real alternative.

## Consequences
What becomes easier, what becomes harder, what is left open.

## References
Commits, files, related records.
```

## Index

| No. | Decision | Date | Status |
|-----|----------|------|--------|
| [0001](0001-qt-free-atomics-qt-boundary-in-connector.md) | Qt-free atomics, one Qt boundary per protocol in the Connector | 2026-04-25 | Accepted |
| [0002](0002-no-central-data-model.md) | No central data model — modules are wired by signals | 2026-04-27 | Accepted |
| [0003](0003-influx-line-protocol-as-internal-contract.md) | InfluxDB Line Protocol as the internal data contract | 2026-04-28 | Accepted |
| [0004](0004-data-gaps-as-line-breaks.md) | Data gaps are shown as line breaks, one watchdog per field | 2026-05-14 | Accepted |
| [0005](0005-pipelines-by-composition.md) | Protocol pipelines by composition, not inheritance | 2026-06-05 | Accepted |
| [0006](0006-module-discovery-via-entry-points.md) | Module discovery via Python Entry Points | 2026-06-12 | Accepted |
| [0007](0007-wiring-mediator.md) | A Wiring mediator resolves subscriptions by field name | 2026-06-22 | Accepted |
| [0008](0008-modules-own-their-settings.md) | Each module owns its settings group | 2026-07-07 | Accepted |
| [0009](0009-pyright-as-ci-gate.md) | pyright as a CI gate | 2026-08-28 | Accepted |
| [0010](0010-node-red-rejected.md) | Node-RED as a base considered and rejected | 2026-09-06 | Accepted |
| [0011](0011-interfaces-enforced-at-class-creation.md) | Interfaces enforced at class creation (`__init_subclass__`, Protocols) | 2026-09-06 | Accepted |
| [0012](0012-several-instances-per-module-type.md) | Several instances per module type | 2026-09-10 | Accepted |
| [0013](0013-live-module-management.md) | Modules are added and removed at runtime, no restart | 2026-09-15 | Accepted |
| [0014](0014-ui-widgets-split-into-controller-and-view.md) | UI widgets split into controller and view | 2026-09-21 | Accepted |
| [0015](0015-module-contracts-checked-at-load-time.md) | Module contracts are checked at load time | 2026-09-30 | Accepted |
| [0016](0016-device-neutral-defaults.md) | Device-neutral defaults, no device presets | 2026-10-04 | Accepted |
| [0017](0017-csv-session-files.md) | One CSV file per session, grow-only header, part file when locked | 2026-10-04 | Accepted |
| [0018](0018-malformed-lines-and-values.md) | A malformed line is dropped whole, a malformed value only itself | 2026-10-05 | Accepted |
| [0019](0019-serial-withheld.md) | Serial is withheld until a per-device codec exists | 2026-10-10 | Accepted |
