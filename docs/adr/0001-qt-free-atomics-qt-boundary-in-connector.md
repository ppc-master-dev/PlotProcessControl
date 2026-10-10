# 0001. Qt-free atomics, one Qt boundary per protocol in the Connector

- **Status:** Accepted
- **Date:** 2026-04-25

## Context

The first MQTT client mixed everything in one class: the paho network client, Line Protocol
parsing and a Qt signal to the UI. It could not be tested without a running Qt application
and a broker, and a second protocol (Serial) would have duplicated the parsing.

## Decision

Code is split into layers by its dependency on Qt:

- **Atomic** — plain Python, no PySide6 import. One job each: a transport (`MqttController`,
  `SerialController`), the `InfluxParser`/`InfluxBuilder`, `SignalFilter`, `CsvWriter`,
  `FieldBuffer`. Atomics report results through a plain callback
  (`set_output_callback()`), not through Qt signals.
- **Pipeline** — still Qt-free; composes a transport with parser and builder
  (`MqttPipeline`, `SerialPipeline`, common base `Pipeline`).
- **Connector** — the only Qt class per protocol. It wraps the pipeline, turns callbacks into
  Qt signals (`dataReady`, `statusChanged`), and contributes menus and the config dialog.

Qt knowledge sits in the Connector and nowhere below it. There is no separate wrapper layer
between atomic and Connector. Processors and UI widgets follow the same split
(e.g. `SignalFilter` → `QtDataFilter`, `FieldBuffer` → `QtPlotTemplate`).

## Alternatives considered

- **One class per protocol with Qt inside** (the starting point). Simple, but untestable in
  isolation and not reusable outside the GUI.
- **Thin Qt wrappers around each atomic** (tried for the parser, removed on 2026-05-12). Every
  atomic got its own QObject twin; the Qt knowledge ended up spread over many small classes
  without adding anything a Connector couldn't do.

## Consequences

- Atomics and pipelines are unit-tested without `QApplication`; a test can feed raw payloads
  and assert the parsed records.
- The same pipeline could serve a non-Qt front end (CLI, service) without change.
- Threading stays contained: paho's network thread only reaches Qt through the Connector's
  signals, which Qt queues onto the GUI thread.
- A new protocol means a new transport atomic plus a small Connector; parsing and building are
  reused.

## References

- `ppc/connectors/atomic/`, `ppc/connectors/mqtt/mqtt_connector.py`,
  `ppc/connectors/abc/connector.py`
- MQTT client decoupled from Qt on 2026-05-20; pipeline layer in `9224e3e`; common
  `Pipeline` base in `1dd9546`
- Related: 0005
