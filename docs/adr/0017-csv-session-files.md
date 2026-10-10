# 0017. One CSV file per session, grow-only header, part file when locked

- **Status:** Accepted
- **Date:** 2026-10-04 (part files since 2026-10-05)

## Context

The CSV writer appended every record to the first file of the day and took its header from
that file. Two problems showed up in recorded data: a second session with different fields
(here: a test rig, then the espresso machine) landed under the first session's header, and a
field that appeared only now and then shifted every column after it.

On Windows a third problem was found by reading the code: Excel locks a CSV file it has open.
Every write then failed and the records were dropped for as long as the file stayed open.

## Decision

- **One file per writer session** (`<YYYY-MM-DD>/<HHhMMmSSs>.csv`), `_2`, `_3` for sessions started in
  the same second; a new file at midnight as before.
- **Grow-only header:** the writer keeps the column list of its session. A new field is
  appended as a new last column and the header is rewritten (temporary file + atomic
  replace). A missing field leaves an empty cell. Columns are never removed or reordered within
  a session; earlier rows are not padded.
- Column order: `time`, `time_str`, then the fields in order of first appearance.
- **Locked file:** on `PermissionError` the session continues in `<session>_partN.csv`, the
  record is retried once, one warning per switch. Other `OSError`s (e.g. disk full) are not
  handled this way, so they don't produce a cascade of new files.
- The in-memory column list only grows once the row is on disk, so a failed write cannot leave
  the header and the file out of step.

## Alternatives considered

- **A fixed column set from the configuration.** Would lose fields that appear later and need
  configuration before recording.
- **Buffer while locked and write later.** Unbounded memory while a file stays open; a part
  file uses the existing rollover mechanism instead.

## Consequences

- Every file is self-consistent: one header, every row aligned to it.
- Reading a whole session may mean concatenating its part files.
- Older rows in a file have fewer cells than the header; standard CSV readers fill them as
  empty.
- The lock behavior is simulated in tests and was confirmed on Windows on 2026-10-10: opening
  the current file in Excel makes the session continue in a new part file.

## References

- `ppc/processors/atomic/csv_writer.py`, `ppc/processors/atomic/influx_csv_writer.py`
- `7e1c147` (session files, grow-only header), `fc83f1e` (part files)
