# PPC User Manual

> **Applies to:** PPC 0.1.0, build `bbfc3d9` (2026-10-10).
> Menu names and behaviour described here are those of that build. A later build may differ —
> check `git log` since `bbfc3d9` before relying on details.

This manual covers using PPC: getting data in, showing it, sending setpoints and recording.
Installation is in the [README](../../README.md); a Windows broker setup is in
[mosquitto_windows.md](mosquitto_windows.md).

---

## 1. First start

On the very first start a **Module Setup** dialog lists every available module, all checked:

| Group       | Modules                                      |
|-------------|----------------------------------------------|
| Connectors  | `mqtt`                                       |
| Processors  | `csv_writer`, `data_filter`, `text_filter`   |
| UI Elements | `plot_t_act`, `input_t_set`, `display_board` |

Uncheck what you don't need and press OK. Cancel activates everything. The choice can be
changed any time later via **PPC → Modules** (section 7).

**After the first start the window shows nothing yet — that is expected.** PPC ships without
any device-specific preset: no MQTT topic, no filtered field, no subscription. Data only
appears once these steps are done:

1. Connect a data source (section 2).
2. Create a Filter for each field you want to see (section 3).
3. Subscribe a Plot or the Display Board to those fields (section 4).

All menus live under **PPC** in the menu bar, plus **Language** (Deutsch / English /
Nederlands, switches without restart).

---

## 2. Getting data in

PPC expects InfluxDB Line Protocol, e.g. `espresso t_act=93.1,boil="HEATING"`. Numbers become
numeric fields, quoted values become text fields (they may contain spaces and commas).

- A **malformed line** is dropped as a whole — e.g. a missing comma between fields
  (`m a=1 b=2`), a missing space, an invalid timestamp, or no valid field at all.
- A **single malformed value** only drops that field; the rest of the line still arrives.
  `nan`, `inf` and other values outside the Line Protocol grammar count as malformed.

### MQTT

**PPC → Connection → MQTT → Configure...**

| Field           | Meaning                                                                  |
|-----------------|--------------------------------------------------------------------------|
| Broker, Port    | Address of the MQTT broker, default `127.0.0.1:1883`                     |
| Subscribe Topic | What PPC listens to; wildcards allowed (`device/#`)                      |
| Publish Topic   | Where setpoints are sent; a concrete topic, no wildcards                 |
| Keep Alive (s)  | Broker keep-alive interval                                               |

**Scan...** listens on the broker for 5 seconds and offers every topic that published in that
time. A device that publishes less often may need a second scan.

Without a Subscribe Topic PPC does not connect at all (log: `No Connection Profile!`). Once a
broker has been saved, MQTT connects automatically on every start.

> Subscribe and publish topic must not overlap. If the subscribe filter also matches the
> publish topic, the broker echoes every setpoint straight back, and the Input shows it as
> confirmed even with the device switched off.

A device that separates the two directions by topic makes this easy. Example, the diyPresso One
with the [MQTT-extended firmware](https://github.com/ppc-master-dev/diyPresso-One/tree/development): it publishes
its state on `diyPressoOne/<MAC>/state` and accepts settings on `diyPressoOne/<MAC>/set`.

| Field           | Value                                                   |
|-----------------|---------------------------------------------------------|
| Subscribe Topic | `diyPressoOne/+/state` — every machine's state, no `/set` |
| Publish Topic   | `diyPressoOne/<MAC>/set` — the one machine to control   |

**Scan...** shows the `…/<MAC>/state` topic; copy its MAC into the publish topic. The `/set`
topic itself never shows up in a scan — only PPC publishes there. The machine accepts `t_set`,
`P`, `I` and `D`, and adopts a value only while idle and no earlier than 10 s after receiving it.

### Serial (not available)

A Serial connector exists in the code but is not offered by this build. It only understands
one Line Protocol record per line, and a device with its own serial format (e.g. the
diyPresso's state output) needs an exchangeable per-device codec, which is planned but not
implemented. An older install that had Serial active logs
`unknown module key 'serial'` on start and continues with MQTT.

### Connection state

Each connector has **Connect / Disconnect / Reconnect / Configure...** in its submenu and an
indicator in the status bar (green `MQTT ●` when connected, red `MQTT ○` otherwise).

---

## 3. Filtering

Only filtered fields reach the display. Each Filter handles exactly one field. The quickest way
to create them: wait until data arrives, then **PPC → Modules → Processors → Add Filter...** —
it lists every field seen so far; select several to get one Filter each.

### Filter (numbers)

Menu: **PPC → Processing → *name (field)***

| Action                   | Effect                                                             |
|--------------------------|--------------------------------------------------------------------|
| Set Field...             | Field to extract                                                   |
| Set Name...              | Display name in the menu                                           |
| Set Range...             | Min/Max; values outside are dropped. Empty = no bound              |
| Set Window...            | Moving average over the last *n* values (1 = raw)                  |
| Set Outlier Threshold... | Drops a value that jumps more than this from the last accepted one. Empty = off |
| Reset                    | Clears the moving average and the outlier reference                |

> A single jump beyond the threshold is dropped as a spike. If the next value confirms the new
> level (within the threshold of the dropped one), the jump counts as a real step and the
> Filter follows it. A disturbance that lasts two values at a similar level therefore passes.

### Text Filter

For text fields such as a machine state (`HEATING`, `READY`) or an error code.
**PPC → Modules → Processors → Add Text Filter...**

| Action            | Effect                                                         |
|-------------------|----------------------------------------------------------------|
| Set Field...      | Field to extract                                               |
| Set Name...       | Display name in the menu                                       |
| Set Max Length... | Longer text is cut and ends with `…`                           |

Text fields can only be shown on the Display Board; Plot and Input don't offer them.

---

## 4. Showing data

Each UI element has its own menu under **PPC → UI Widget**.

### Plot

Scrolling 10-minute trend, up to 4 fields, one coloured axis each. A field that sends nothing
for 10 seconds shows a gap instead of a line drawn across the outage.

| Action           | Effect                                                         |
|------------------|----------------------------------------------------------------|
| Rename...        | Plot name                                                      |
| Subscribe to...  | Fields to plot (numeric Filters only)                          |
| Axes...          | Per field: label and range mode                                |

Range modes in **Axes...**: **Auto** (follows the data), **Fixed** (Min/Max),
**Mean ± Δ** (centred on the mean of the visible window).

### Display Board

Latest value of any number of fields, numbers and text side by side.

| Action           | Effect                                                         |
|------------------|----------------------------------------------------------------|
| Rename...        | Board name                                                     |
| Subscribe to...  | Fields to show (numeric and text Filters)                      |
| Labels...        | Display label per field                                        |
| Stale After...   | Seconds without data until a row shows `—` (default 15, 0 = never) |

A row turns to a grey `—` when its field stops arriving, and comes back with the next value.
This also clears fields a device only sends while they are active — an error code disappears
from the board once the device stops reporting it. Choose a timeout of about three send
intervals: shorter and a single late message blanks the row.

### Input (setpoints)

Type a value into **Set Value** and press Enter. **Setpoint** shows the value the device
reports back, not the one typed.

Both `,` and `.` are read as decimal point, in every language — `93,5` and `93.5` both send
93.5. Digit grouping is not accepted: `1,000` is 1.0, never 1000.

| Action               | Effect                                                     |
|----------------------|------------------------------------------------------------|
| Set Send Tag...      | Field name the value is sent as                            |
| Set Feedback Tag...  | Field that confirms it (defaults to the send tag)          |
| Set Name...          | Widget title                                               |
| Set Range...         | Allowed input range; anything outside is refused           |

Without a send tag nothing is sent. The feedback field needs its own Filter to appear under
Setpoint. Over MQTT the value goes to the connector's Publish Topic.

---

## 5. Recording (CSV)

The CSV Writer records **every received record, unfiltered**, into

```
~/ppc/DataHistory/<YYYY-MM-DD>/<HHhMMmSSs>.csv
```

- **One file per session** — each start of PPC (or a newly added CSV Writer) begins a new
  file; a session running past midnight continues in a new file in the next day's folder.
- **Columns:** `time` (device timestamp, Unix seconds), `time_str` (PC wall-clock), then the
  fields in the order they first arrived.
- **Columns only grow.** A field appearing mid-session is added as a new last column; a field
  missing from a record leaves its cell empty. Columns never shift or disappear. Rows written
  before a column existed simply end earlier — spreadsheet tools read that as empty cells.

**PPC → Processing → CSV Writer**

| Action               | Effect                                                     |
|----------------------|------------------------------------------------------------|
| Open Output Folder   | Opens `~/ppc/DataHistory`                                  |
| Configure Fields...  | Comma-separated list: `field` or `field=Label`. Empty = all fields |

Changing fields or labels mid-session adds new columns; the old ones stay, empty from then on.

**Opening a file while recording.** On Windows, Excel locks a CSV it has open. PPC then
continues the session in `<HHhMMmSSs>_part2.csv` (then `_part3`, ...) next to it and stays there
after Excel is closed — nothing is lost, the session is just split across files. To open the
data in Excel without the split, copy the file first. Excel in a German locale also expects `;`
and puts everything into column A on double-click; use **Data → From Text/CSV** with comma as
delimiter instead.

---

## 6. Where things live

| What        | Where                                                                       |
|-------------|-----------------------------------------------------------------------------|
| Settings    | Linux: `~/.config/PlotProcessControl/DiyPresso.conf` · Windows: registry `HKEY_CURRENT_USER\Software\PlotProcessControl\DiyPresso` |
| Recordings  | `~/ppc/DataHistory/`                                                        |
| Logs        | `~/ppc/log/` — one file per start                                           |

Everything set via the menus is saved immediately and restored on the next start. To start
over completely, close PPC and delete the settings; the Module Setup dialog appears again.

```bat
:: Windows — optional backup, then delete (restore with: reg import ppc_settings_backup.reg)
reg export "HKCU\Software\PlotProcessControl\DiyPresso" ppc_settings_backup.reg
reg delete "HKCU\Software\PlotProcessControl\DiyPresso" /f
```

```bash
# Linux — move the file aside (move it back to restore)
mv ~/.config/PlotProcessControl/DiyPresso.conf ~/.config/PlotProcessControl/DiyPresso.conf.bak
```

---

## 7. Adding and removing modules

**PPC → Modules** — changes apply immediately, no restart.

- **Connectors:** check or uncheck `mqtt`.
- **Processors / UI Elements:** the current instances are listed, followed by **Add ...** per
  type and **Remove ...**. Several instances of one type are possible (e.g. two Plots, one
  Filter per field). Removing an instance also deletes its settings.

---

## 8. Troubleshooting

| Symptom / log message                                        | Cause and fix                                              |
|--------------------------------------------------------------|------------------------------------------------------------|
| Window stays empty                                           | Not configured yet — see section 1                         |
| `No Connection Profile!`                                     | MQTT has no Subscribe Topic — section 2                    |
| Status bar `MQTT` not green                                  | Broker unreachable: check address/port, firewall (1883)    |
| `'…' subscribes to 'x', but no active Filter produces it`    | Field subscribed but no Filter for it — add one (section 3) |
| `'…' subscribes to 'x', but cannot display TextSample`       | A text field subscribed on a Plot or Input — use the Display Board |
| A field is missing from **Subscribe to...**                  | No Filter for it yet, or a text field on a Plot/Input      |
| Filter shows nothing although data arrives                   | Value outside **Set Range** — check the range                |
| `No send tag set — value not sent`                           | Input has no send tag — **Set Send Tag...**                |
| Setpoint confirmed although the device is off                | Subscribe topic also matches the publish topic — section 2 |
| `Parse failed: …`                                            | Line is not valid Line Protocol and was dropped — section 2; the reason is in the log file |
| `dropped malformed field(s) …`                               | Single values were dropped, the rest arrived — fix them at the sender |
| `… is locked (…), continuing in …_part2.csv`                 | The CSV is open in another program (Excel) — section 5     |
