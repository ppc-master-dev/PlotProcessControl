# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for FieldBuffer.

import pytest
from ppc.ui.atomic.field_buffer import FieldBuffer


def test_empty_buffer_has_no_values():
    b = FieldBuffer()
    assert b.get_values() == []
    assert b.get_times() == []


def test_latest_none_when_empty():
    b = FieldBuffer()
    assert b.latest() is None


def test_append_stores_value():
    b = FieldBuffer()
    b.append(42.0)
    assert b.get_values() == [42.0]


def test_append_without_timestamp_leaves_times_empty():
    b = FieldBuffer()
    b.append(42.0)
    assert b.get_times() == []


def test_append_with_timestamp_stores_both():
    b = FieldBuffer()
    b.append(42.0, timestamp=1000.0)
    assert b.get_values() == [42.0]
    assert b.get_times() == [1000.0]


def test_latest_returns_most_recent_value():
    b = FieldBuffer()
    b.append(1.0)
    b.append(2.0)
    assert b.latest() == pytest.approx(2.0)


def test_maxlen_drops_oldest_value():
    b = FieldBuffer(maxlen=2)
    b.append(1.0)
    b.append(2.0)
    b.append(3.0)
    assert b.get_values() == [2.0, 3.0]


def test_maxlen_drops_oldest_timestamp_in_lockstep():
    b = FieldBuffer(maxlen=2)
    b.append(1.0, timestamp=100.0)
    b.append(2.0, timestamp=200.0)
    b.append(3.0, timestamp=300.0)
    assert b.get_times() == [200.0, 300.0]


def test_maxlen_one_behaves_as_single_value_holder():
    b = FieldBuffer(maxlen=1)
    b.append(1.0)
    b.append(2.0)
    assert b.get_values() == [2.0]
    assert b.latest() == pytest.approx(2.0)


def test_clear_empties_both_deques():
    b = FieldBuffer()
    b.append(1.0, timestamp=100.0)
    b.clear()
    assert b.get_values() == []
    assert b.get_times() == []
    assert b.latest() is None


# ── mean() ───────────────────────────────────────────────────────────────────────

def test_mean_of_retained_values():
    b = FieldBuffer(maxlen=3)
    for v in (1.0, 2.0, 3.0, 4.0):  # 1.0 drops out
        b.append(v, 0.0)
    assert b.mean() == 3.0


def test_mean_skips_nan_gap_markers():
    b = FieldBuffer()
    for v in (2.0, float('nan'), 4.0):
        b.append(v, 0.0)
    assert b.mean() == 3.0


def test_mean_none_when_empty_or_only_gaps():
    b = FieldBuffer()
    assert b.mean() is None
    b.append(float('nan'), 0.0)
    assert b.mean() is None


# ── max_age — time-window eviction ──────────────────────────────────────────────────

def test_max_age_drops_samples_older_than_the_window():
    b = FieldBuffer(max_age=10.0)
    for t in (100.0, 105.0, 111.0):  # 100.0 is 11 s behind the newest
        b.append(t, timestamp=t)
    assert b.get_times() == [105.0, 111.0]
    assert b.get_values() == [105.0, 111.0]


def test_max_age_keeps_any_number_of_samples_inside_the_window():
    b = FieldBuffer(max_age=10.0)
    for i in range(1000):  # 100 Hz for 10 s — a count-based cap of 10 would keep 0.1 s
        b.append(float(i), timestamp=i / 100)
    assert len(b.get_values()) == 1000


def test_max_age_and_maxlen_both_apply():
    b = FieldBuffer(maxlen=2, max_age=100.0)
    for t in (1.0, 2.0, 3.0):
        b.append(t, timestamp=t)
    assert b.get_times() == [2.0, 3.0]


def test_max_age_ignored_without_timestamps():
    b = FieldBuffer(max_age=1.0)
    b.append(1.0)
    b.append(2.0)
    assert b.get_values() == [1.0, 2.0]
