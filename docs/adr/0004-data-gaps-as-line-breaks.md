# 0004. Data gaps are shown as line breaks, one watchdog per field

- **Status:** Accepted
- **Date:** 2026-05-14 (per-field since 2026-08-29)

## Context

The trend plot draws a line between consecutive samples. When a device stops sending —
network loss, a stalled connector that never reports a disconnect — the plot simply keeps
showing the last line segment. A frozen value looks exactly like a stable process value. For
an operator this is the dangerous case: missing data that looks valid.

Initially the plot buffer was also zero-filled, which drew a flat line at 0 on startup.

## Decision

- Plot buffers start empty; nothing is drawn before the first real sample.
- Every plotted field has its **own watchdog timer**. Each sample restarts it; when it runs
  out (10 s), a `NaN` sample is appended to that field's curve. pyqtgraph breaks the line at
  `NaN`, so the gap is visible, and the time axis keeps scrolling.
- The timeout was derived from the device's former 5 s send interval: two missed messages
  make a connection loss likely.
- The Display Board applies the same idea to its values ("Stale After…").

## Alternatives considered

- **Insert zero** on timeout. Draws a false measurement (0 °C is a value, not "unknown").
- **One watchdog per widget** — the first implementation. Since a plot can show several
  fields, one live field kept the timer alive while another had silently stopped. Replaced by
  one timer per field.
- **Rely on the connection status.** Covers a dropped broker connection, but not a device
  that stays connected and stops publishing a field.

## Consequences

- Signal loss is visible per field, without depending on the transport's own status.
- The gap marker is stamped with the receiver's clock, while samples carry the sender's
  timestamp when the message has one. This assumes both clocks are roughly in sync; with
  noticeable skew the marker lands out of order. No better solution yet.
- The fixed 10 s does not fit every source: a device that sends less often than every 10 s
  shows gaps between valid samples. A timeout derived from the observed interval would fix
  that.

## References

- `ppc/ui/widgets/plot/plot_controller.py` (`_start_watchdog()`, `_inject_nan()`)
- Per-field watchdog in `2742926`
