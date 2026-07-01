# Plot, Process & Control

[![CI](https://github.com/ppc-master-dev/PlotProcessControl/actions/workflows/ci.yml/badge.svg)](https://github.com/ppc-master-dev/PlotProcessControl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)

A PySide6 desktop application for live monitoring and setpoint control of the
[DiYPressoOne](https://github.com/...) DIY espresso machine via MQTT.

Designed with industrial HMI conventions in mind — scrolling trend display,
validated setpoint input, and clear signal-loss indication.

![Screenshot placeholder](docs/screenshot.png)
<!-- A short GIF showing live data flow is more effective than a static screenshot -->

## Features

- **Live trend** — scrolling time window, NaN gap on signal loss (no false interpolation)
- **Signal conditioning** — outlier rejection and configurable moving average via `SignalFilter`
- **Setpoint control** — labeled input widget with configurable range validation
- **MQTT** — connect / disconnect / configure without restart; status indicator
- **Persistence** — broker, port, topic and language saved via QSettings
- **CSV export** — every received data point written to timestamped file
- **i18n** — DE / EN; runtime language switch without restart

## Requirements

- Python 3.12
- Dependencies: `pip install -r requirements.txt`
  - PySide6 6.x, paho-mqtt 2.1.x, pyqtgraph 0.14.x
- MQTT broker — local [Mosquitto](https://mosquitto.org/) recommended
- DiYPressoOne hardware or compatible MQTT source

## Installation

```bash
git clone https://github.com/your-user/plot-process-control.git
cd plot-process-control
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

First start: **Connectors → Configure** — enter broker address, save with OK.
Subsequent starts auto-connect if a broker is configured.

## Data Format

Plot, Process & Control expects InfluxDB Line Protocol payloads over MQTT:

```
measurement field=value[,field=value] [timestamp_ns]
```

Example:
```
espresso temperature=93.5,pressure=9.1 1778061600000000000
```

## Architecture

```
               ┌─────────────────────┐
               │    ModuleManager    │  ◄── main.py
               └──────────┬──────────┘
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
 ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
 │  Connector-  │  │  Processing- │  │  UiElement-  │
 │  Manager     │  │  Manager     │  │  Manager     │
 └──────────────┘  └──────────────┘  └──────────────┘
        └╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┬╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┘
                           ╎
                   ┌──────┴──────┐
                   │   Wiring    │
                   └──────┬──────┘
                           ╎
        ┌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┴╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┐

 MqttConnector ─┬─► QtDataFilter ──► PlotTemplate
                └─► QtCsvWriter  ──► CSV file
```

- **ModuleManager** — Facade; the only interface `main.py` touches
- **ConnectorManager** — owns all active Connectors; emits `dataReady({fields})` (internal contract)
- **ProcessingManager** — fans the dict out to all active Processors
- **UiElementManager** — owns PlotTemplate and InputTemplate widgets; maintains the field subscription table
- **Wiring** — Mediator (dashed); connects `QtDataFilter.filterOutput → PlotTemplate.replot` per subscribed field, and `InputTemplate.valueOutput → ConnectorManager.send()` (broadcast; tag gating deferred)
- **Atomic / Qt split** — pure-Python core classes (Qt-free, unit-testable), thin Qt wrapper on top

## Tests

```bash
pytest tests/
```

Unit tests (signal filter, parser), Qt-signal tests (`pytest-qt`) and integration tests
against a local MQTT broker. Integration tests auto-skip when no broker is available.

## Known Limitations

- Currently configured for the DiYPressoOne use case — broker topic and field names
  are set via the config dialog; a multi-device registry is planned (not yet implemented)
- NL translations are placeholders — strings fall back to English
- No TLS support yet (port 8883 / MQTT over SSL)

## Credits

Built for the [DiYPressoOne](https://github.com/...) open hardware project.

## Contributing

Found a bug or have a suggestion? [Open an issue](https://github.com/your-user/plot-process-control/issues).
Please open an issue before starting significant work so we can discuss direction first.

## License

MIT — see [LICENSE](LICENSE)
