# 0005. Protocol pipelines by composition, not inheritance

- **Status:** Accepted
- **Date:** 2026-06-05

## Context

`MqttController` inherited from `paho.mqtt.Client`. Its public interface was therefore the
whole paho API — any caller could reach into the client, and a paho update could change PPC's
interface. The CSV writer had a similar problem the other way round: one class mixed session
handling, timestamp conversion and file I/O.

## Decision

Pipelines are assembled from parts they own, not from base classes they extend:

- `MqttController` holds the paho client as a private member and exposes only what PPC uses
  (`set_settings()`, `start_connection()`, `stop_connection()`, `send()`, callbacks).
- `Pipeline` composes a transport, an `InfluxParser` and an `InfluxBuilder`; `MqttPipeline`
  and `SerialPipeline` only add what differs per protocol.
- The CSV path is split the same way: `CsvWriter` (writes a row) → `InfluxCsvWriter`
  (session files, timestamp column) → `QtCsvWriter` (Qt slot, menu).

Inheritance is kept for PPC's own role contracts (`Connector`, `Processor`, `UiElement`),
where it expresses "is a module of this role", not reuse of implementation.

## Alternatives considered

- **Keep inheriting from the library class.** Less code, but couples PPC's interface to a
  third-party API and makes the transport hard to replace with a test double.

## Consequences

- A transport is replaceable in tests by any object with the same few methods.
- The third-party API surface is limited to one class per library.
- The parts are reusable: Serial got parser and builder for free.

## References

- `ppc/connectors/atomic/mqtt.py`, `ppc/connectors/atomic/pipeline.py`,
  `ppc/processors/atomic/`, `ppc/processors/csv_writer/`
- `7962e48` (file I/O split), `9224e3e` (MQTT to composition), `1dd9546` (`Pipeline` base)
- Related: 0001
