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
## Accepted values enter a fixed-size deque; update() returns their mean.
##
## Dual purpose:
##   - Plot quality: suppresses sensor spikes before display.
##   - FMI readiness: produces a time-discrete, conditioned sample suitable for FMI master pull.
## @ingroup processing
class SignalFilter:

    ## @param window    Number of samples in the moving average window (>= 1).
    ## @param max_delta Maximum allowed absolute change between consecutive accepted values.
    ##                  Pass None to disable outlier rejection.
    def __init__(self, window: int = 5, max_delta: float | None = None):
        self._window_size = window
        self._window    = deque(maxlen=window)
        self._max_delta = max_delta
        self._last      = None

    ## @brief Submit a new sample.
    ## @param value Incoming numeric value.
    ## @return Moving average of the current window, or None if the value was rejected as an outlier.
    def update(self, value: float):
        if self._max_delta is not None and self._last is not None:
            if abs(value - self._last) > self._max_delta:
                return None

        self._last = value
        self._window.append(value)
        return sum(self._window) / len(self._window)

    ## @brief Reset filter state — clears the window and the outlier baseline.
    def reset(self):
        self._window.clear()
        self._last = None

    ## @brief Current moving-average window size.
    @property
    def window(self) -> int:
        return self._window_size

    ## @brief Change the moving-average window size. Clears accumulated state — samples taken
    ## at the old window size don't have a well-defined meaning at the new one.
    def set_window(self, window: int):
        self._window_size = window
        self._window = deque(maxlen=window)
        self._last = None

    ## @brief Current outlier-rejection threshold, or None if outlier rejection is disabled.
    @property
    def max_delta(self) -> float | None:
        return self._max_delta

    ## @brief Change the outlier-rejection threshold. Pass None to disable outlier rejection.
    ## Unlike set_window(), this does not reset accumulated state — the moving-average window
    ## and outlier baseline remain meaningful regardless of the threshold applied to future samples.
    def set_max_delta(self, max_delta: float | None):
        self._max_delta = max_delta
