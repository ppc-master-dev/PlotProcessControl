# 0010. Node-RED as a base considered and rejected

- **Status:** Accepted
- **Date:** 2026-09-06 (recorded; the choice of a Python/Qt desktop application dates from
  the project start)

## Context

PPC's data already travels over MQTT. Node-RED with its dashboard nodes could subscribe to the
same broker and show trends, gauges and input fields with little effort. That raises the
question why PPC builds its own desktop application at all.

PPC is developed as a bachelor thesis whose subject is the software architecture itself: a
modular, testable pipeline for process data, with documented design decisions.

## Decision

PPC stays a Python/Qt desktop application with its own module architecture. Node-RED is not
used as the base.

## Alternatives considered

- **Node-RED for the UI**, with only the protocol layer in Python. Would have produced a
  working dashboard much faster. It would also have moved most of the interesting decisions —
  how modules are composed, wired, configured and tested — into a low-code tool's flow editor,
  where they are neither typed nor unit-tested.

## Consequences

- More code to write and maintain than a dashboard tool would need.
- The design of the pipeline is explicit, typed and covered by tests.
- Node-RED remains a possible *additional* front end: because the Qt-free layers (0001) and
  the broker are independent of the GUI, a Node-RED dashboard can subscribe to the same topics
  without any change to PPC. This has not been demonstrated yet.

## References

- Related: 0001
