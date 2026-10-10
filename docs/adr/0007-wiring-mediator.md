# 0007. A Wiring mediator resolves subscriptions by field name

- **Status:** Accepted
- **Date:** 2026-06-22

## Context

Every filter's output was relayed to every plot widget, and each widget discarded the fields
it didn't recognize. Which plot showed which filter's data was only implied by matching
strings in three config places, checked by nothing. The reverse direction had a real bug:
every setpoint was sent through every active connector — with MQTT and Serial pointing at
different devices, a setpoint for one would also have reached the other.

## Decision

A plain-Python mediator, `Wiring`, owns the connections that cross manager boundaries:

- **Filter → UI element (read side):** each filter declares the field it produces; each UI
  element has a subscription list of fields. `Wiring.resolve()` connects a filter's output to
  exactly the elements subscribed to its field. An element never searches for its source.
- **Input → Connector (send side):** setpoints go to `ConnectorManager.send()`, which passes a
  tag only to connectors that accept it (`accepts_tag()`).
- `reset()` disconnects everything `resolve()` connected, so a subscription change re-wires
  without duplicate connections.
- Connections inside one domain (connector status, `dataReady` → processors) stay plain
  forwards in `ModuleManager`.

The two directions deliberately use **opposite defaults**: on the read side a subscription is
matched automatically by name — receiving a field you don't use costs nothing. On the send
side a connector must accept a tag explicitly, because a wrong match sends a real setpoint to
a real device.

## Alternatives considered

- **Keep the broadcast and self-filtering.** Scales to any number of producers and consumers,
  but leaves the producer–consumer relation implicit and invisible.
- **Move the existing `connect()` calls into a class** without matching logic. Would only give
  the broadcast a new address; a separate class is justified only by the matching itself.
- **Auto-match on the send side too.** Rejected for the reason above.

## Consequences

- Who shows what is explicit, persisted (subscription table) and changeable at runtime.
- Unresolvable subscriptions are visible: a subscribed field no filter produces, or a filter
  type a widget can't display, is logged as a warning instead of silently showing nothing.
- The lookup is keyed by field name only. Two filters producing the same field name collide —
  the last one wins. Separating them (e.g. by device tag) is open and tied to tag-based
  routing (see 0003).
- `Wiring` is the hinge between the data flow (pipes and filters) and the configuration
  (menus and settings change the table, `Wiring` applies it).

## References

- `ppc/managers/wiring.py`, `ppc/managers/connector_manager.py` (`send()`, `accepts_tag()`)
- Direct filter→plot connection in `d1e777f`; `Wiring` in `5b73be6`; send routing in
  `e1b403f` and `5de2176`
- Related: 0002, 0013
