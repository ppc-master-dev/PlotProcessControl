# 0003. InfluxDB Line Protocol as the internal data contract

- **Status:** Accepted
- **Date:** 2026-04-28

## Context

PPC receives measurements from a device and passes them through several modules — filters,
a CSV writer, plots, a display board — and sends setpoints back. The modules need one data
shape they can all rely on, independent of where the data came from.

The first device, the diyPresso One, already publishes its state over MQTT in a form close to
InfluxDB Line Protocol (`measurement field=value,field=value [timestamp]`). Line Protocol is
also the write format of InfluxDB and Telegraf, so data in this shape can later be forwarded
to a time-series database without conversion.

## Decision

Every Connector translates its wire format into one internal record: a flat mapping of
**field name → typed value plus a `time` key** (`{fields + timestamp}`).

- Values keep Line Protocol's types: `int` (`i` suffix), `bool` (`t`/`true`/… literals),
  `float` (plain numbers), `str` (quoted strings).
- The timestamp is converted from nanoseconds to seconds; a line without timestamp gets the
  time of reception.
- Measurement name and tags are not part of the record; the parser exposes them separately
  (`InfluxParser.get_measurement_name()`).
- The outgoing direction uses the same format: `InfluxBuilder` serializes a setpoint as a
  Line Protocol line.

All shapes on the internal bus derive from this record and are named in `ppc/contracts.py`
(the *InfluxDB Line Contract Family*):

| Shape | Content | Produced by → consumed by |
|---|---|---|
| `ContractDict` | the full record | Connector → Processors |
| `FieldSample` | `(field, timestamp, float)` | Filter → Plot, Input, Display Board |
| `TextSample` | `(field, timestamp, str)` | Text Filter → Display Board |
| `SetPoint` | `(field, value)` | Input → Connector |

## Alternatives considered

- **Structured record** (`{measurement, tags: {…}, fields: {…}, timestamp}`). Planned first:
  tags and fields are semantically different, and the measurement name might be needed for
  routing. Dropped one day later in favor of the flat record — no consumer needed the
  structure, every consumer would have had to unpack it. Revisit when tag-based routing is
  designed.
- **A format of PPC's own** (e.g. JSON objects). Would have required a conversion on the
  device side and again before any database export, with no gain.

## Consequences

- Connectors are the only place that knows a wire format; everything behind them is
  protocol-independent.
- Data can be written to InfluxDB-compatible storage without transformation.
- Tags are not available downstream. Two devices publishing the same field name collide —
  the last producer wins. Routing by tag (e.g. by device) needs an extension of the contract.
- A device with its own format (e.g. the diyPresso's serial output) needs a translation step
  in its Connector before it can be used (see 0019).
- Until 2026-09-30 the shapes were declared but not enforced; see 0015.

## References

- `ppc/connectors/atomic/influx_parser.py`, `ppc/connectors/atomic/influx_builder.py`
- `ppc/contracts.py` — contract family, introduced in `5b73be6`
- [InfluxDB Line Protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
