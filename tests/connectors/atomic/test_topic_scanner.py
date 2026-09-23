# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for TopicScanner (paho client mocked) and subscribe_candidates().

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.atomic.topic_scanner import TopicScanner, subscribe_candidates


@pytest.fixture
def scanner():
    with patch('ppc.connectors.atomic.topic_scanner.mqtt.Client') as MockClient:
        client = MagicMock()
        MockClient.return_value = client
        yield TopicScanner(), client


def _msg(topic):
    m = MagicMock()
    m.topic = topic
    return m


def _reason(failure):
    r = MagicMock()
    r.is_failure = failure
    return r


# ── TopicScanner ───────────────────────────────────────────────────────────────

def test_start_connects_async_without_blocking(scanner):
    sc, client = scanner
    sc.start("broker.local", 1883)
    client.connect_async.assert_called_once_with("broker.local", 1883)
    client.loop_start.assert_called_once()
    client.connect.assert_not_called()


def test_subscribes_to_everything_once_connected(scanner):
    sc, client = scanner
    sc.start("broker.local", 1883)
    sc._on_connect(client, None, None, _reason(False), None)
    client.subscribe.assert_called_once_with("#")
    assert sc.connected()


def test_failed_connect_is_reported_and_does_not_subscribe(scanner):
    sc, client = scanner
    sc.start("broker.local", 1883)
    sc._on_connect(client, None, None, _reason(True), None)
    client.subscribe.assert_not_called()
    assert not sc.connected()


def test_stop_returns_seen_topics_sorted_and_deduplicated(scanner):
    sc, client = scanner
    sc.start("broker.local", 1883)
    for t in ["b/x", "a/y", "b/x"]:
        sc._on_message(client, None, _msg(t))
    assert sc.stop() == ["a/y", "b/x"]
    client.loop_stop.assert_called_once()
    client.disconnect.assert_called_once()


def test_restart_forgets_previous_scan(scanner):
    sc, client = scanner
    sc.start("broker.local", 1883)
    sc._on_message(client, None, _msg("old/topic"))
    sc.stop()
    sc.start("broker.local", 1883)
    assert sc.stop() == []


def test_stop_when_idle_is_harmless(scanner):
    sc, _ = scanner
    assert sc.stop() == []


# ── subscribe_candidates() ─────────────────────────────────────────────────────

def test_candidates_include_topic_and_every_parent_wildcard():
    assert subscribe_candidates(["diyPressoOne/state/A1B2"]) == [
        "diyPressoOne/#",
        "diyPressoOne/state/#",
        "diyPressoOne/state/A1B2",
    ]


def test_candidates_merge_shared_prefixes():
    assert subscribe_candidates(["a/b", "a/c"]) == ["a/#", "a/b", "a/c"]


def test_single_level_topic_has_no_wildcard_parent():
    assert subscribe_candidates(["status"]) == ["status"]
