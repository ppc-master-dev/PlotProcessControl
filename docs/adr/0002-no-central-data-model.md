# 0002. No central data model — modules are wired by signals

- **Status:** Accepted
- **Date:** 2026-04-27

## Context

Early PPC followed a model–view layout: incoming records were appended to a central model
(`DataList`), which emitted an update signal; the plot then fetched the newest element and
the CSV writer was called from the model. Every new consumer had to be added to the model,
and the model held a copy of data that each consumer buffered again anyway.

## Decision

There is no central data store. Data flows as a stream from producer to consumer:

```
Connector ─dataReady─► Processors (Filter, Text Filter, CSV Writer)
Filter ─filterOutput─► UI elements (Plot, Display Board, Input)
Input ─valueOutput─► Connector.send()
```

- Each consumer keeps only the state it needs itself — the plot its time window
  (`FieldBuffer`), the input its latest value.
- Connections are made by the managers (`ModuleManager`, `Wiring`, see 0007), not by the
  modules; a module knows neither its sources nor its sinks.
- On the Qt side the connections are Qt signals; inside the Qt-free layers a single callback
  per event (see 0001).

## Alternatives considered

- **Keep the central model** and let all consumers observe it. Keeps a single place to look
  at "the data", but duplicates buffering and makes the model a bottleneck for every change.
- **An own `Observable` class** (`register()`/`notify()`) as a reusable subject for all
  sources. Planned at the time; never needed — Qt signals already provide multi-subscriber
  notification on the Qt side, and the atomics need exactly one receiver each.

## Consequences

- New consumers are added without touching producers.
- There is no single place that holds the history of a session; the CSV file is the
  persistent record.
- A replay of recorded sessions would be a second producer feeding the same consumers (a CSV
  reader as source). Not implemented; live and replay must then not feed the same plot at the
  same time.

## References

- Predates the repository; the model was gone by the initial commit `8babbb2`.
- `ppc/managers/module_manager.py`, `ppc/managers/wiring.py`
- Related: 0001, 0007
