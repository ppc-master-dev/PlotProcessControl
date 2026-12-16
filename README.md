# Plot, Process & Control

[![CI](https://github.com/ppc-master-dev/PlotProcessControl/actions/workflows/ci.yml/badge.svg)](https://github.com/ppc-master-dev/PlotProcessControl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)

A PySide6 desktop application for live monitoring and setpoint control of the
[diyPresso One](https://github.com/diyPresso/diyPresso-One) DIY espresso machine over MQTT.

Designed with industrial HMI conventions in mind — scrolling trend display,
validated setpoint input, and clear signal-loss indication.

![PPC live on a diyPresso One during a shot: setpoint and PID inputs on the left, four fields with one coloured axis each, status boards below](assets/screenshot.png)
<!-- A short GIF showing live data flow is more effective than a static screenshot -->

## Features

- **Live trend** — scrolling time window, one coloured Y axis per field (auto, fixed or
  mean ± Δ range), NaN gap on signal loss per field (no false interpolation)
- **Display Board** — latest numeric and text values at a glance, blanked when they go stale
- **Signal conditioning** — outlier rejection and configurable moving average via `SignalFilter`
- **Setpoint control** — labeled input widget with range validation and read-back of the
  device's confirmed value
- **MQTT** — connect / disconnect / configure without restart; status indicator per connection
- **Live module management** — add or remove Connectors, Processors and UI widgets from a
  running instance via the Modules menu; changes take effect immediately, no restart required
- **Persistence** — active modules, their instance settings, field subscriptions and language
  all saved via QSettings
- **CSV export** — one file per session, columns grow as new fields arrive; continues in a
  part file while the current one is locked (e.g. open in Excel)
- **i18n** — DE / EN; runtime language switch without restart

## Requirements

- Python 3.12
- Dependencies: `pip install -e .`
  - PySide6 ≥6.6, paho-mqtt ≥2.1, pyqtgraph ≥0.13, pyserial ≥3.5
- MQTT broker — local [Mosquitto](https://mosquitto.org/) recommended;
  Windows setup: [docs/guides/mosquitto_windows.md](docs/guides/mosquitto_windows.md)
- diyPresso One hardware or compatible MQTT source

## Installation

```bash
git clone git@github.com:ppc-master-dev/PlotProcessControl.git
cd PlotProcessControl
python startup.py          # creates .venv, installs PPC, compiles the translations (.qm)
.venv/bin/python main.py   # Windows: .venv\Scripts\python.exe main.py
```

`startup.py` uses the standard library only and handles the venv layout of Linux, macOS and Windows.
Run from an already active virtual environment, it installs into that one instead.
`--dev` adds the test and type-check tools; `--qm-only` just recompiles `translations/*.ts`
after a translation change.

On Windows, double-click `PPC.bat` to start PPC from `.venv` without a console window — a
double-click on `main.py` would use the global Python, which lacks the dependencies.

First start: a setup dialog lets you pick which Connectors, Processors and UI widgets to
activate. PPC ships without device presets, so the window stays empty until a connection,
Filters and subscriptions are set up — see the [User Manual](docs/guides/user_manual.md).

## Data Format

PPC reads and writes InfluxDB Line Protocol, one record per message:

```
<measurement>[,<tag_key>=<tag_value>[,…]] <field_key>=<field_value>[,…] [<timestamp>]
```

- Field values: numbers (`93.5`; integers need an `i` suffix — `128` without one is read as
  the float `128.0`), booleans (`t`, `true`, …) and quoted strings (`"READY"`).
- The timestamp is optional and in nanoseconds; without one, PPC uses the time of reception.
- Tags are accepted but not used yet.

Incoming, e.g. the state of a diyPresso One (shortened):
```
measurement t_set=98.00,t_act=93.10,h_pwr=12.00,r_lvl=64.30,shots=128,boil="READY",brew="IDLE"
```

Outgoing, a setpoint sent by an Input widget:
```
input t_set=95.00
```

## Architecture

```
                             ModuleManager  ◄── main.py
            ┌──────────────────────┼─────────────────────────────┐
     ConnectorManager      ProcessingManager             UiElementManager
            │ owns                 │ owns                        │ owns
            ▼                      ▼                             ▼
─LP─► MqttConnector ═dict═╦═► QtDataFilter ┄FieldSample┄► Plot, Input, DisplayBoard
◄─LP─       ▲             ╠═► QtTextFilter ┄TextSample┄┄► DisplayBoard
            │             ╚═► QtCsvWriter  ─────────────► CSV file
            │
            └┄┄ send() ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄ SetPoint ┄┄┄┄┄┄┄┄┄┄┄┄┄┄ Input

─── I/O   ═══ direct (ModuleManager)   ┄┄┄ resolved by Wiring   LP = InfluxDB Line Protocol
╦╠╚ fan-out: every record reaches every Processor; send() reaches only the Connectors
    whose accepts_tag() matches
```

- **ModuleManager** — Facade; the only interface `main.py` touches. Also reacts to module
  add/remove/toggle events (see below) and re-resolves Wiring accordingly.
- **ConnectorManager** — owns all active Connectors (MQTT); emits `dataReady({fields})`
  (internal contract)
- **ProcessingManager** — fans the dict out to all active Processors (`QtDataFilter`,
  `QtTextFilter`, `QtCsvWriter`)
- **UiElementManager** — owns active Plot, Input and DisplayBoard widgets; maintains the field
  subscription table
- **Wiring** — Mediator (dotted); connects each Processor's `filterOutput` to every subscribed
  UI widget's `on_field_sample()`, and each Input widget's `valueOutput` to
  `ConnectorManager.send()`, which routes only to the Connector(s) that accept that tag
- **Atomic / Qt split** — pure-Python core classes (Qt-free, unit-testable); the Connector is
  the only Qt boundary per protocol

The design decisions behind this structure are recorded as Architecture Decision Records in
[docs/adr](docs/adr/README.md).

### Live module management

Connectors, Processors and UI widgets are discovered dynamically via Python Entry Points, not
hardcoded. Which ones are active is configurable at any time from the **Modules** menu — adding
or removing an instance takes effect immediately in the running application: it's instantiated
(or torn down) on the spot, wired into the live signal graph, and its menu/status widget/layout
placement appears (or disappears) without restarting. No module selection requires a restart.

## Tests

```bash
pytest tests/
```

Unit tests (atomics, managers, widgets), Qt-signal tests (`pytest-qt`) and integration tests
through the real main window and against a local MQTT broker. The broker tests start their own
Mosquitto and skip when the `mosquitto` binary is not installed. CI also runs `pyright` as a
type-check gate.

## Known Limitations

- Ships without device presets — broker, topics and fields are set via the menus per
  install; a multi-device registry is planned (not yet implemented)
- NL translations are placeholders — strings fall back to English
- No TLS support yet (port 8883 / MQTT over SSL)
- Serial is not offered by the app: the connector exists in the code, but both connectors
  hardcode the Line Protocol parser and builder. Devices with their own format (e.g. the
  diyPresso One's serial output) need an exchangeable per-device codec covering both
  directions (Strategy pattern) — planned, not implemented

## Credits

Built for the [diyPresso One](https://github.com/diyPresso/diyPresso-One) open hardware project.

## Contributing

**Code freeze until 31 January 2027:** this code is part of a submitted bachelor's thesis
under assessment, so no changes will be merged before February 2027. Issues are welcome
in the meantime. See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## License

MIT — see [LICENSE](LICENSE)
