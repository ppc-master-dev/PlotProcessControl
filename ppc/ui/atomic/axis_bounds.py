# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Display bounds for a Y axis: a small margin around the requested range. No Qt dependency.

import math

MARGIN = 0.03  ##< Margin on each side, as a fraction of the requested span.


## @brief Widen [y_min, y_max] by MARGIN of its span on each side, then round each bound outward
## to the margin's own order of magnitude — the requested range stays fully visible with a
## little air, and the axis ends on round values instead of e.g. -4.5 / 154.5.
## @return (lower, upper); the input unchanged if the span isn't positive.
## @ingroup ui
def padded_bounds(y_min: float, y_max: float, margin: float = MARGIN) -> tuple[float, float]:
    span = y_max - y_min
    if span <= 0:
        return y_min, y_max
    pad = span * margin
    step = 10 ** math.floor(math.log10(pad))
    lower = math.floor((y_min - pad) / step) * step
    upper = math.ceil((y_max + pad) / step) * step
    digits = max(0, -math.floor(math.log10(step)))  # drop float noise like 88.9000000001
    return round(lower, digits), round(upper, digits)
