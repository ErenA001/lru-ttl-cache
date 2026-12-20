import pytest

from lruttl import LRUCache


def test_returns_remaining_time_and_counts_down(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    assert c.ttl_remaining("a") == pytest.approx(10.0)
    clock.advance(3)
    assert c.ttl_remaining("a") == pytest.approx(7.0)


def test_entry_without_ttl_returns_none(clock):
    c = LRUCache(2, clock=clock)
    c.put("a", 1)
    c.put("b", 2, ttl=None)
    assert c.ttl_remaining("a") is None
    assert c.ttl_remaining("b") is None
    clock.advance(1_000_000)
    assert c.ttl_remaining("a") is None


def test_per_entry_ttl_overrides_default(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1, ttl=4)
    c.put("b", 2, ttl=None)
    assert c.ttl_remaining("a") == pytest.approx(4.0)
    assert c.ttl_remaining("b") is None


def test_missing_key_raises_key_error(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    with pytest.raises(KeyError):
        c.ttl_remaining("nope")


def test_expired_entry_raises_exactly_at_deadline(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    clock.advance(9)
    assert c.ttl_remaining("a") == pytest.approx(1.0)
    clock.advance(1)  # t == deadline -> already expired, same as get()
    with pytest.raises(KeyError):
        c.ttl_remaining("a")


def test_rewriting_refreshes_but_reading_does_not(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    clock.advance(6)
    c.get("a")
    assert c.ttl_remaining("a") == pytest.approx(4.0)  # read did not extend
    c.put("a", 2)
    assert c.ttl_remaining("a") == pytest.approx(10.0)  # write did


def test_has_no_side_effects(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    c.put("b", 2)
    before = c.stats()
    c.ttl_remaining("a")
    assert c.stats() == before
    c.put("c", 3)  # "a" must still be the LRU entry
    assert "a" not in c
    assert "b" in c and "c" in c


def test_expired_entry_is_not_removed_by_query(clock):
    c = LRUCache(2, ttl=5, clock=clock)
    c.put("a", 1)
    clock.advance(5)
    with pytest.raises(KeyError):
        c.ttl_remaining("a")
    assert len(c) == 1  # still stored, nothing counted
    assert c.stats().expirations == 0
