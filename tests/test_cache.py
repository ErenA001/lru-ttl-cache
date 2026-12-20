import math

import pytest

from lruttl import LRUCache


def test_put_get_and_default():
    c = LRUCache(2)
    c.put("a", 1)
    assert c.get("a") == 1
    assert c.get("missing") is None
    assert c.get("missing", 42) == 42


def test_evicts_least_recently_used():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")  # a becomes most recent, b is now LRU
    c.put("c", 3)
    assert "b" not in c
    assert "a" in c and "c" in c


def test_capacity_one():
    c = LRUCache(1)
    c.put("a", 1)
    c.put("b", 2)
    assert list(c) == ["b"]
    assert c.stats().evictions == 1
    c.put("b", 3)  # update, no eviction
    assert c.stats().evictions == 1
    assert c["b"] == 3


def test_update_existing_key_does_not_evict_and_refreshes_recency():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.put("a", 10)
    assert len(c) == 2
    assert c.stats().evictions == 0
    assert list(c) == ["a", "b"]
    c.put("c", 3)  # evicts b, the LRU
    assert "b" not in c and c["a"] == 10


def test_iteration_is_most_recent_first():
    c = LRUCache(3)
    for k in "abc":
        c[k] = k.upper()
    assert list(c) == ["c", "b", "a"]
    c.get("a")
    assert list(c) == ["a", "c", "b"]
    assert c.items() == [("a", "A"), ("c", "C"), ("b", "B")]


def test_contains_and_peek_do_not_touch_recency_or_stats():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    assert "a" in c
    assert c.peek("a") == 1
    assert c.stats().hits == 0 and c.stats().misses == 0
    c.put("c", 3)  # a is still the LRU entry
    assert "a" not in c


def test_dunder_methods():
    c = LRUCache(2)
    c["a"] = 1
    assert c["a"] == 1
    assert len(c) == 1
    del c["a"]
    assert len(c) == 0
    with pytest.raises(KeyError):
        c["a"]
    with pytest.raises(KeyError):
        del c["a"]


def test_delete_returns_bool():
    c = LRUCache(2)
    c.put("a", 1)
    assert c.delete("a") is True
    assert c.delete("a") is False


def test_none_value_is_a_real_value():
    c = LRUCache(2)
    c.put("a", None)
    assert "a" in c
    assert c["a"] is None


def test_clear_keeps_cache_usable():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.clear()
    assert len(c) == 0 and list(c) == []
    c.put("c", 3)
    assert c["c"] == 3


def test_unhashable_key_raises_type_error():
    c = LRUCache(2)
    with pytest.raises(TypeError):
        c.put([1], 1)


@pytest.mark.parametrize("bad", [0, -1])
def test_invalid_capacity_value(bad):
    with pytest.raises(ValueError, match="capacity"):
        LRUCache(bad)


@pytest.mark.parametrize("bad", ["3", 2.5, True, None])
def test_invalid_capacity_type(bad):
    with pytest.raises(TypeError, match="capacity"):
        LRUCache(bad)


@pytest.mark.parametrize("bad", [0, -1, math.nan, math.inf])
def test_invalid_ttl_value(bad):
    with pytest.raises(ValueError, match="ttl"):
        LRUCache(2, ttl=bad)
    c = LRUCache(2)
    with pytest.raises(ValueError, match="ttl"):
        c.put("a", 1, ttl=bad)
    assert len(c) == 0  # a failed put must not change the cache


def test_invalid_ttl_type():
    with pytest.raises(TypeError, match="ttl"):
        LRUCache(2, ttl="10")
