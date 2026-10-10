# 0016. Device-neutral defaults, no device presets

- **Status:** Accepted
- **Date:** 2026-10-04

## Context

PPC was built against one device, the diyPresso One, and its defaults showed it: the MQTT
topic, the writable tags, filter fields and ranges, the input's tag and the plot subscriptions
were preset in `ppc/config.py` with that machine's values. A new user with another device got
an application pre-configured for a machine they don't have, and some values (e.g. a default
send tag) could silently go to the wrong device.

## Decision

`ppc/config.py` contains no device-specific values. A fresh install starts **unconfigured**:

- no topic, no filter fields, no ranges, no subscriptions;
- filter bounds left empty mean "unbounded";
- MQTT accepts every tag for sending, like Serial; the Input widget refuses to send until a
  send tag is set, instead of sending an empty one.

Everything device-specific is entered through the menus and persisted per install (0008).

## Alternatives considered

- **Keep the diyPresso as default.** Convenient for the original setup, misleading for anyone
  else.
- **Device presets** — a registry of known devices to choose from on first start. Useful, but
  needs a format and a place to maintain them; planned, not implemented.

## Consequences

- PPC makes no assumption about the device; the first start shows an empty window, and the
  user manual walks through the setup.
- Values that an existing installation never saved explicitly came from `config.py` and are
  gone after the update. Accepted while the repository was not public.
- Tests that need device values opt in through a fixture; a test guards against presets
  returning to `config.py`, and a fresh-install test runs the new-user path through the real
  window.

## References

- `ppc/config.py`, `tests/test_config.py`, `tests/integration/test_fresh_install.py`
- `211ab6f`
