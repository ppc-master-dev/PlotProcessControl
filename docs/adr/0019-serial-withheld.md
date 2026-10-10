# 0019. Serial is withheld until a per-device codec exists

- **Status:** Accepted
- **Date:** 2026-10-10

## Context

The Serial connector shares the pipeline of the MQTT connector, including its hard-wired Line
Protocol parser and builder. It therefore only understands one Line Protocol record per line.
The device it was meant for, the diyPresso One, speaks its own format on the serial port:
`key:value, key:value, …` state lines without measurement or timestamp, interleaved with boot
messages, command replies and controller diagnostics; settings are written with its own
`PUT settings …` commands.

Offered in the application, Serial looked usable but would have logged every line of the
diyPresso as a parse error and sent setpoints the device does not understand.

## Decision

The Serial connector is not offered by the application:

- its Entry Point is commented out in `pyproject.toml`, and it is removed from the default
  connectors in `ppc/config.py`;
- the code and its unit tests stay in the repository.

It returns once a connector can be given a **codec** per device: one object that both decodes
incoming lines (`decode(raw) -> record | None`, ignoring foreign lines quietly) and encodes
setpoints (`encode(tag, value) -> str`), selected in the connector's configuration, with the
Line Protocol codec as one implementation among others.

## Alternatives considered

- **Keep Serial, marked "experimental".** The previous state; documented, but still offered in
  every menu.
- **Remove the code.** Throws away a working transport and pipeline that the codec will build on.

## Consequences

- Users see only what works: MQTT.
- An installation that had Serial active logs an unknown module key on start and continues
  without it. Installations need a reinstall for the change, since Entry Points live in the
  installed package metadata (0006).
- The codec is also the path for other devices with their own format over MQTT.

## References

- `pyproject.toml`, `ppc/config.py`, `ppc/connectors/serial/`
- `1660ef9`
- Related: 0003, 0006
