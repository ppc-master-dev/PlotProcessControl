# Setting up a Mosquitto broker on Windows

> **Written 2026-10-01** against the Mosquitto 2.0 series on Windows 10/11.
> Installer names, default settings, paths and Windows dialogs change over time —
> if something below doesn't match what you see, the
> [Mosquitto documentation](https://mosquitto.org/documentation/) is authoritative.

This guide sets up a local MQTT broker on a Windows machine so that PPC (running on the
same machine) and devices on the same network can exchange data through it.

## Do you need your own broker?

If a broker is already running on another machine in the network, PPC can simply connect
to it: **PPC → Connection → MQTT → Configure...**, enter that machine's IP. Check first
that the port is reachable, in PowerShell:

```powershell
Test-NetConnection <broker-ip> -Port 1883
```

`TcpTestSucceeded : True` means it is. If not, that machine's firewall blocks port 1883, or
the network isolates its clients from each other (see Troubleshooting).
A broker on the Windows machine itself is useful when you want to be independent of the
shared one, test locally, or have no broker on the network at all.

## 1. Install

1. Download the **64-bit Windows installer** from <https://mosquitto.org/download/>
   (file name like `mosquitto-2.x.y-install-windows-x64.exe`).
2. Run it as administrator. Keep the component **Service** selected — Mosquitto then runs
   in the background and starts with Windows.
3. Default install directory: `C:\Program Files\mosquitto`. The command line tools
   (`mosquitto_sub`, `mosquitto_pub`) live there too, but are **not** on `PATH` — call them
   with the full path or from that directory.

## 2. Allow connections from the network

Since 2.0, Mosquitto without a `listener` line only accepts connections from the machine
itself (`localhost`). For other devices to connect, a listener must be configured.

1. Open **Notepad as administrator** and open `C:\Program Files\mosquitto\mosquitto.conf`.
2. Add at the end:

   ```
   listener 1883
   allow_anonymous true
   ```

3. Save, then restart the service in an **administrator** command prompt:

   ```
   net stop mosquitto
   net start mosquitto
   ```

> **Security:** `allow_anonymous true` lets *anyone* on the network publish — including
> setpoints to the machine PPC controls. PPC can't authenticate against a broker yet
> (username/password are missing from its MQTT dialog — T129), so a password file isn't an
> option for now. Limit who can reach the port instead (step 3), and don't use this setup
> outside a trusted lab network.

## 3. Open the Windows firewall

PPC on the same machine connects via `localhost` and needs no firewall rule. Devices on the
network do. In an **administrator PowerShell**, allow port 1883 only from the device(s)
that should publish — replace the address with your device's IP:

```powershell
New-NetFirewallRule -DisplayName "Mosquitto MQTT" -Direction Inbound -Protocol TCP `
    -LocalPort 1883 -RemoteAddress 192.168.1.50 -Action Allow
```

Several devices: `-RemoteAddress 192.168.1.50,192.168.1.51`.

The Windows machine's own IP (for configuring devices) is shown by `ipconfig` →
"IPv4 Address". In a network with DHCP it can change between sessions.

## 4. Test

In a command prompt, from `C:\Program Files\mosquitto`:

```
mosquitto_sub -h localhost -t "test/#" -v
```

In a second window:

```
mosquitto_pub -h localhost -t test/hello -m "hi"
```

The first window prints `test/hello hi`. To test from another machine, use the Windows IP
instead of `localhost` there.

## 5. Connect PPC

1. **PPC → Modules → Connectors**: `mqtt` checked.
2. **PPC → Connection → MQTT → Configure...**: Broker `localhost`, Port `1883`,
   Subscribe Topic e.g. `diyPressoOne/#` (or use **Scan...** to see what arrives), OK.
3. The status bar shows **MQTT ●** in green once connected.

The device (e.g. the diyPresso) must publish to *this* broker — set its MQTT host to the
Windows machine's IP. A device configured for a hostname that the network redirects
elsewhere (e.g. a local DNS override pointing a public broker name at another machine)
still ends up at that other broker.

## Optional: bridge to an existing broker

Instead of reconfiguring the device, the Windows broker can mirror topics from another
broker on the network. Add to `mosquitto.conf` (replace the address) and restart the service:

```
connection lab-broker
address 192.168.1.10:1883
topic diyPressoOne/# both 0
```

`both` forwards in both directions: measurements from the device reach the Windows broker,
setpoints PPC publishes locally reach the device. Use `in` instead to only receive.

## Troubleshooting

- **Service won't start after editing the config:** a typo in `mosquitto.conf`. Run
  `mosquitto -c "C:\Program Files\mosquitto\mosquitto.conf" -v` in an administrator prompt
  (with the service stopped) — it prints the offending line.
- **PPC connects, other devices don't:** firewall rule missing or `-RemoteAddress` wrong;
  check that the `listener 1883` line is present.
- **Devices can't reach the Windows machine at all:** some networks (guest/university
  Wi-Fi) isolate clients from each other. Then only a broker the network itself provides,
  or a wired/separate network, works.
- **No data in PPC, broker reachable:** check the subscribe topic with **Scan...**, and the
  session log under `%USERPROFILE%\ppc\log`.
