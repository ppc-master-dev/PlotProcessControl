# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic per-field sample buffer, shared by "in"/"inout" UI elements. No Qt dependency.

from collections import deque


## @brief Fixed-size ring buffer for one field's samples. Covers both history (Plot, maxlen =
## window size) and single-latest-value (Input, maxlen = 1) with the same class — the latter
## is a Plot buffer with a window of one, not a separate concept.
## @note timestamp is optional per append() — Input never needs it (on_field_sample() discards
## the timestamp it's handed) and get_times() simply stays empty for that use, rather than
## forcing every caller to supply one.
## @ingroup ui
class FieldBuffer:

    ## @param maxlen  Number of samples retained. None means unbounded.
    ## @param max_age Seconds of history retained, measured back from the newest timestamp —
    ##                bounds a Plot's buffer by its time window instead of by a sample count
    ##                that only fits one sample rate. None means no age limit. Has no effect on
    ##                samples appended without a timestamp.
    def __init__(self, maxlen: int | None = None, max_age: float | None = None):
        self._times  = deque(maxlen=maxlen)
        self._values = deque(maxlen=maxlen)
        self._max_age = max_age




    ## @brief Append one sample.
    ## @param value     The sample value.
    ## @param timestamp Optional — omit when the caller has no use for history (Input).
    def append(self, value, timestamp: float | None = None):
        if timestamp is not None:
            self._times.append(timestamp)
        self._values.append(value)
        if timestamp is not None and self._max_age is not None:
            self._drop_older_than(timestamp - self._max_age)


    ## @brief Drop samples (oldest first) whose timestamp is before cutoff.
    def _drop_older_than(self, cutoff: float):
        while self._times and self._times[0] < cutoff:
            self._times.popleft()
            self._values.popleft()




    ## @brief All retained values, oldest first.
    def get_values(self) -> list:
        return list(self._values)

    ## @brief All retained timestamps, oldest first. Empty if append() was never given one.
    def get_times(self) -> list:
        return list(self._times)

    ## @brief Most recently appended value, or None if the buffer is empty.
    def latest(self):
        return self._values[-1] if self._values else None

    ## @brief Mean of the retained values, skipping NaN gap markers; None if none are left.
    def mean(self) -> float | None:
        real = [v for v in self._values if v == v]  # NaN != NaN
        return sum(real) / len(real) if real else None




    ## @brief Drop all retained samples.
    def clear(self):
        self._times.clear()
        self._values.clear()
