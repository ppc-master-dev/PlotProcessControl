# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for padded_bounds().

import pytest
from ppc.ui.atomic.axis_bounds import padded_bounds


@pytest.mark.parametrize("y_min, y_max, expected", [
    (0.0, 150.0, (-5.0, 155.0)),       # pad 4.5 -> step 1
    (89.17, 95.17, (88.9, 95.4)),      # pad 0.18 -> step 0.1
    (0.0, 1200.0, (-40.0, 1240.0)),    # pad 36 -> step 10
    (-10.0, 10.0, (-10.6, 10.6)),      # pad 0.6 -> step 0.1, already round
])
def test_padded_and_rounded_outward(y_min, y_max, expected):
    assert padded_bounds(y_min, y_max) == pytest.approx(expected)


@pytest.mark.parametrize("y_min, y_max", [(0.0, 150.0), (89.17, 95.17), (3.3, 3.31), (-7.0, 1e5)])
def test_requested_range_plus_margin_always_inside(y_min, y_max):
    lower, upper = padded_bounds(y_min, y_max)
    pad = (y_max - y_min) * 0.03
    assert lower <= y_min - pad + 1e-9
    assert upper >= y_max + pad - 1e-9


def test_extra_margin_from_rounding_stays_small():
    lower, upper = padded_bounds(0.0, 150.0)
    assert (upper - lower) <= 150.0 * 1.1


def test_non_positive_span_returned_unchanged():
    assert padded_bounds(5.0, 5.0) == (5.0, 5.0)
