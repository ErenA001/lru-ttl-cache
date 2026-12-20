from lruttl import LRUCache


def test_entry_expires_exactly_at_deadline(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    clock.advance(9)
    assert c.get("a") == 1
    clock.advance(1)  # t == 10 == deadline
    assert c.get("a") is None


def test_per_entry_ttl_overrides_default(clock):
    c = LRUCache(3, ttl=10, clock=clock)
    c.put("a", 1)  # default ttl: 10
    c.put("b", 2, ttl=5)
    c.put("c", 3, ttl=None)  # never expires
    clock.advance(5)
    assert c.get("b") is None
    assert c.get("a") == 1
    clock.advance(5)
    assert c.get("a") is None
    assert c.get("c") == 3


def test_rewriting_a_key_refreshes_ttl(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    clock.advance(8)
    c.put("a", 2)  # new deadline: 18
    clock.advance(8)  # t = 16
    assert c.get("a") == 2
    clock.advance(2)  # t = 18
    assert c.get("a") is None


def test_reading_does_not_extend_ttl(clock):
    c = LRUCache(2, ttl=10, clock=clock)
    c.put("a", 1)
    clock.advance(6)
    assert c.get("a") == 1
    clock.advance(4)
    assert c.get("a") is None


def test_expiry_is_lazy(clock):
    c = LRUCache(2, ttl=5, clock=clock)
    c.put("a", 1)
    clock.advance(5)
    assert len(c) == 1  # still stored: nobody touched it
    assert "a" not in c  # touching it removes it
    assert len(c) == 0
    assert c.stats().expirations == 1


def test_expired_get_is_a_miss_not_a_hit(clock):
    c = LRUCache(2, ttl=5, clock=clock)
    c.put("a", 1)
    clock.advance(5)
    assert c.get("a", "gone") == "gone"
    s = c.stats()
    assert (s.hits, s.misses, s.expirations) == (0, 1, 1)


def test_purge_expired_removes_only_expired(clock):
    c = LRUCache(3, clock=clock)
    c.put("a", 1, ttl=5)
    c.put("b", 2, ttl=5)
    c.put("c", 3)
    clock.advance(5)
    assert c.purge_expired() == 2
    assert list(c) == ["c"]
    assert c.stats().expirations == 2


def test_iteration_and_peek_skip_expired_without_removing(clock):
    c = LRUCache(2, clock=clock)
    c.put("a", 1, ttl=5)
    c.put("b", 2)
    clock.advance(5)
    assert list(c) == ["b"]
    assert c.peek("a", "x") == "x"
    assert len(c) == 2  # peek / iteration never mutate


def test_put_over_expired_key_overwrites(clock):
    c = LRUCache(2, clock=clock)
    c.put("a", 1, ttl=5)
    clock.advance(5)
    c.put("a", 2)
    assert c["a"] == 2
    assert len(c) == 1


def test_delete_of_expired_entry_reports_false(clock):
    c = LRUCache(2, clock=clock)
    c.put("a", 1, ttl=5)
    clock.advance(5)
    assert c.delete("a") is False
    assert len(c) == 0


def test_expired_entries_still_occupy_slots_until_evicted(clock):
    c = LRUCache(2, clock=clock)
    c.put("a", 1, ttl=5)
    c.put("b", 2)
    clock.advance(5)
    c.put("c", 3)  # full: LRU entry "a" (expired) is evicted
    assert c.stats().evictions == 1
    assert list(c) == ["c", "b"]
