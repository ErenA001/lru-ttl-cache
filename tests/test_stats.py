import dataclasses

import pytest

from lruttl import LRUCache


def test_counters_and_hit_ratio():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")  # hit
    c.get("z")  # miss
    c.put("c", 3)  # evicts b
    c.get("b")  # miss
    s = c.stats()
    assert (s.hits, s.misses, s.evictions, s.expirations) == (1, 2, 1, 0)
    assert s.requests == 3
    assert s.hit_ratio == pytest.approx(1 / 3)
    assert (s.size, s.capacity) == (2, 2)


def test_hit_ratio_without_requests_is_zero():
    assert LRUCache(1).stats().hit_ratio == 0.0


def test_getitem_counts_like_get():
    c = LRUCache(1)
    c["a"] = 1
    c["a"]
    with pytest.raises(KeyError):
        c["b"]
    s = c.stats()
    assert (s.hits, s.misses) == (1, 1)


def test_reset_stats_keeps_entries():
    c = LRUCache(1)
    c.put("a", 1)
    c.get("a")
    c.reset_stats()
    s = c.stats()
    assert (s.hits, s.misses, s.evictions, s.expirations) == (0, 0, 0, 0)
    assert "a" in c


def test_snapshot_is_immutable_and_detached():
    c = LRUCache(1)
    snap = c.stats()
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap.hits = 5  # type: ignore[misc]
    c.get("x")
    assert snap.misses == 0  # old snapshot unaffected
    assert c.stats().misses == 1
