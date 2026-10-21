# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic signal filter: outlier rejection and moving average. No Qt dependency.

from collections import deque


## @brief Conditions a numeric time series: rejects outliers, returns a moving average.
##
## Outlier rejection compares each incoming value against the last accepted value.
## If the absolute delta exceeds max_delta the sample is dropped and update() returns None.
## A rejected sample is kept as a step candidate: if the next sample lies within max_delta of
## it, the signal has moved to a new level, not spiked — that sample is accepted and becomes
## the new baseline. Without this, a genuine step larger than max_delta would be measured
## against the old level forever and the filter would go silent until reset().
## Trade-off: a disturbance lasting two samples at a similar level passes as a step.
## Accepted values enter a fixed-size deque; update() returns their mean — suppresses sensor
## spikes before display.
## @ingroup processing
class SignalFilter:

    ## @param window    Number of samples in the moving average window (>= 1).
    ## @param max_delta Maximum allowed absolute change between consecutive accepted values.
    ##                  Pass None to disable outlier rejection.
    ## @raises ValueError if window < 1.
    def __init__(self, window: int = 5, max_delta: float | None = None):
        self._check_window(window)
        self._window_size = window
        self._window    = deque(maxlen=window)
        self._max_delta = max_delta
        self._last      = None
        self._candidate: float | None = None  ##< Last rejected sample, awaiting confirmation.




    ## @brief Submit a new sample.
    ## @param value Incoming numeric value.
    ## @return Moving average of the current window, or None if the value was rejected as an outlier.
    def update(self, value: float):
        if self._max_delta is not None and self._last is not None:
            if abs(value - self._last) > self._max_delta and not self._confirms_step(value):
                self._candidate = value
                return None

        self._candidate = None
        self._last = value
        self._window.append(value)
        return sum(self._window) / len(self._window)


    ## @brief True if value lies within max_delta of the last rejected sample — two consecutive
    ## samples agreeing on a new level are a real step, not an outlier.
    def _confirms_step(self, value: float) -> bool:
        assert self._max_delta is not None
        return self._candidate is not None and abs(value - self._candidate) <= self._max_delta

    ## @brief Reject a window that can hold no sample: deque(maxlen=0) drops every append, and
    ## update() would divide by the empty window's length on every call.
    @staticmethod
    def _check_window(window: int):
        if window < 1:
            raise ValueError(f"window must be >= 1, got {window}")

    ## @brief Reset filter state — clears the window, the outlier baseline and a pending step.
    def reset(self):
        self._window.clear()
        self._last = None
        self._candidate = None




    ## @brief Current moving-average window size.
    @property
    def window(self) -> int:
        return self._window_size


    ## @brief Change the moving-average window size. Clears accumulated state — samples taken
    ## at the old window size don't have a well-defined meaning at the new one.
    ## @raises ValueError if window < 1; the filter keeps its current window and state.
    def set_window(self, window: int):
        self._check_window(window)
        self._window_size = window
        self._window = deque(maxlen=window)
        self._last = None
        self._candidate = None


    ## @brief Current outlier-rejection threshold, or None if outlier rejection is disabled.
    @property
    def max_delta(self) -> float | None:
        return self._max_delta


    ## @brief Change the outlier-rejection threshold. Pass None to disable outlier rejection.
    ## Unlike set_window(), this does not reset accumulated state — the moving-average window
    ## and outlier baseline remain meaningful regardless of the threshold applied to future samples.
    def set_max_delta(self, max_delta: float | None):
        self._max_delta = max_delta
