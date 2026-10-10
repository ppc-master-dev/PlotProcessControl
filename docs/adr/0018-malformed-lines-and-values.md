# 0018. A malformed line is dropped whole, a malformed value only itself

- **Status:** Accepted
- **Date:** 2026-10-05

## Context

Probing the parser with malformed input showed silent data corruption rather than errors. The
worst case: a missing comma (`m a=1 b=2`) made the parser read `b=2` as the timestamp, replace
it with the receive time and lose `b` without a trace. Other cases: a line without any valid
field produced a record with only a time (an empty CSV row); `float()` let `nan`, `inf` and
`1_000` through; quoted strings containing spaces or commas were split apart; an invalid
timestamp was silently replaced.

## Decision

The parser follows the Line Protocol grammar and distinguishes two kinds of error:

- **Structural errors reject the whole line:** wrong number of sections, an invalid timestamp,
  an unclosed quote, no valid field at all. The line cannot be interpreted reliably, so none of
  it is used.
- **A malformed single value drops only that field:** the line's other values are real
  measurements and are kept. One warning per line names the dropped fields.

Numbers are recognized by the grammar (with `i`/`u` suffixes) instead of `float()`, so `nan`
and `inf` are malformed values. Splitting is quote- and escape-aware.

## Alternatives considered

- **Reject the whole line for any error.** Simpler rule, but one bad sensor value would blank
  out every other measurement in the same message.
- **Accept what `float()` accepts.** Lets `nan`/`inf` reach filters and plots as if they were
  measurements.

## Consequences

- No more silent misreads; every dropped line or field leaves a log entry with the reason.
- A device that sends `nan` for a failed sensor now loses that field (with a warning) instead
  of passing `NaN` on; the plot shows the gap through its watchdog (0004).
- Timestamps are always read as nanoseconds. A sender using seconds would be misread; there is
  no way to tell from a single line.

## References

- `ppc/connectors/atomic/influx_parser.py`
- `da90849`
- Related: 0003
