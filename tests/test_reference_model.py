"""Randomized comparison against a trivially correct OrderedDict model."""

from __future__ import annotations

import random
from collections import OrderedDict
from typing import Any

import pytest

from lruttl import LRUCache

MISSING: Any = object()
OPERATIONS = ("get", "put", "delete", "contains", "peek", "tick")
KEY_SPACE = 10
STEPS = 1500
TTL_CHOICES = (None, 1, 2, 5)
TICK_CHOICES = (0, 1, 2, 3)
SEEDS = range(25)


class ReferenceModel:
    """Same semantics as LRUCache, written the obvious way (MRU = last)."""

    def __init__(self, capacity: int, clock) -> None:
        self.capacity = capacity
        self.clock = clock
        self.data: OrderedDict[int, tuple[int, float | None]] = OrderedDict()

    def _expired(self, expires_at: float | None) -> bool:
        return expires_at is not None and self.clock() >= expires_at

    def get(self, key: int) -> Any:
        if key not in self.data:
            return MISSING
        value, expires_at = self.data[key]
        if self._expired(expires_at):
            del self.data[key]
            return MISSING
        self.data.move_to_end(key)
        return value

    def peek(self, key: int) -> Any:
        if key not in self.data:
            return MISSING
        value, expires_at = self.data[key]
        return MISSING if self._expired(expires_at) else value

    def put(self, key: int, value: int, ttl: float | None) -> None:
        expires_at = None if ttl is None else self.clock() + ttl
        if key in self.data:
            self.data[key] = (value, expires_at)
            self.data.move_to_end(key)
            return
        if len(self.data) >= self.capacity:
            self.data.popitem(last=False)
        self.data[key] = (value, expires_at)

    def delete(self, key: int) -> bool:
        if key not in self.data:
            return False
        _, expires_at = self.data.pop(key)
        return not self._expired(expires_at)

    def contains(self, key: int) -> bool:
        if key not in self.data:
            return False
        if self._expired(self.data[key][1]):
            del self.data[key]
            return False
        return True

    def live_keys(self) -> list[int]:
        return [k for k in reversed(self.data) if not self._expired(self.data[k][1])]


@pytest.mark.parametrize("use_ttl", [False, True])
@pytest.mark.parametrize("seed", SEEDS)
def test_matches_reference_model(seed, use_ttl, clock):
    rng = random.Random(seed)
    capacity = rng.randint(1, 6)
    cache: LRUCache[int, int] = LRUCache(capacity, clock=clock)
    model = ReferenceModel(capacity, clock)
    gets = 0

    for step in range(STEPS):
        op = rng.choice(OPERATIONS)
        key = rng.randrange(KEY_SPACE)

        if op == "get":
            gets += 1
            assert cache.get(key, MISSING) == model.get(key)
        elif op == "put":
            ttl = rng.choice(TTL_CHOICES) if use_ttl else None
            cache.put(key, step, ttl=ttl)
            model.put(key, step, ttl)
        elif op == "delete":
            assert cache.delete(key) == model.delete(key)
        elif op == "contains":
            assert (key in cache) == model.contains(key)
        elif op == "peek":
            assert cache.peek(key, MISSING) == model.peek(key)
        else:
            clock.advance(rng.choice(TICK_CHOICES))

        assert len(cache) == len(model.data)
        assert len(cache) <= capacity
        assert list(cache) == model.live_keys()

    stats = cache.stats()
    assert stats.hits + stats.misses == gets
