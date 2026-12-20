"""LRU cache with optional TTL, built on a dict and a doubly linked list.

Design summary:

* ``dict`` maps key -> :class:`Node` (O(1) lookup).
* :class:`DoublyLinkedList` orders nodes by recency (O(1) reorder / evict).
* Expiry is *lazy*: an expired entry is removed when it is touched, or in bulk
  by :meth:`LRUCache.purge_expired`. No background thread is involved.
* Time comes from an injectable ``clock`` so tests never need ``sleep``.

The cache is **not** thread-safe.
"""

from __future__ import annotations

import enum
import math
import time
from typing import Any, Callable, Generic, Iterator, TypeVar

from .linked_list import DoublyLinkedList, Node
from .stats import CacheStats

K = TypeVar("K")
V = TypeVar("V")
D = TypeVar("D")

Clock = Callable[[], float]


class _Unset(enum.Enum):
    """Type of the :data:`UNSET` marker (distinguishes 'omitted' from ``None``)."""

    UNSET = "UNSET"


#: Pass as ``ttl`` to :meth:`LRUCache.put` to use the cache's default TTL.
#: (``ttl=None`` means "this entry never expires".)
UNSET = _Unset.UNSET

_MISSING: Any = object()


def validate_capacity(capacity: object) -> int:
    """Return ``capacity`` if it is an ``int`` >= 1, else raise."""
    if isinstance(capacity, bool) or not isinstance(capacity, int):
        raise TypeError(
            f"capacity must be an int, got {type(capacity).__name__}"
        )
    if capacity < 1:
        raise ValueError(f"capacity must be >= 1, got {capacity}")
    return capacity


def validate_ttl(ttl: object, name: str = "ttl") -> float | None:
    """Return ``ttl`` as a float (or ``None``), raising on invalid input."""
    if ttl is None:
        return None
    if isinstance(ttl, bool) or not isinstance(ttl, (int, float)):
        raise TypeError(f"{name} must be a number or None, got {type(ttl).__name__}")
    if not math.isfinite(ttl) or ttl <= 0:
        raise ValueError(f"{name} must be a finite number > 0, got {ttl!r}")
    return float(ttl)


class LRUCache(Generic[K, V]):
    """Fixed-capacity cache evicting the least recently used entry.

    Args:
        capacity: maximum number of entries (>= 1).
        ttl: default time-to-live in clock units for new entries, or ``None``
            for entries that never expire.
        clock: zero-argument callable returning the current time as a float.
            Defaults to :func:`time.monotonic`.

    An entry stored at time ``t`` with TTL ``s`` is considered expired when
    ``clock() >= t + s`` (the deadline itself is already expired). Reading an
    entry does not extend its TTL; writing it again does.
    """

    def __init__(
        self,
        capacity: int,
        ttl: float | None = None,
        clock: Clock = time.monotonic,
    ) -> None:
        self._capacity = validate_capacity(capacity)
        self._default_ttl = validate_ttl(ttl, "ttl")
        self._clock = clock
        self._map: dict[K, Node[K, V]] = {}
        self._list: DoublyLinkedList[K, V] = DoublyLinkedList()
        self._hits = 0
        self._misses = 0
        self._evictions = 0
        self._expirations = 0

    # ------------------------------------------------------------------ props
    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def default_ttl(self) -> float | None:
        return self._default_ttl

    # --------------------------------------------------------------- internals
    @staticmethod
    def _is_expired(node: Node[K, V], now: float) -> bool:
        return node.expires_at is not None and now >= node.expires_at

    def _unlink(self, node: Node[K, V]) -> None:
        self._list.remove(node)
        del self._map[node.key]

    def _expire(self, node: Node[K, V]) -> None:
        self._unlink(node)
        self._expirations += 1

    def _evict_one(self) -> None:
        node = self._list.pop_back()
        if node is None:
            return
        del self._map[node.key]
        self._evictions += 1

    def _resolve_ttl(self, ttl: float | None | _Unset) -> float | None:
        if ttl is UNSET:
            return self._default_ttl
        return validate_ttl(ttl, "ttl")  # type: ignore[arg-type]

    # -------------------------------------------------------------- operations
    def get(self, key: K, default: D | None = None) -> V | D | None:
        """Return the value for ``key`` and mark it most recently used.

        Counts a hit or a miss. An expired entry is removed, counted as an
        expiration and reported as a miss.
        """
        node = self._map.get(key)
        if node is None:
            self._misses += 1
            return default
        if self._is_expired(node, self._clock()):
            self._expire(node)
            self._misses += 1
            return default
        self._list.move_to_front(node)
        self._hits += 1
        return node.value

    def peek(self, key: K, default: D | None = None) -> V | D | None:
        """Read without side effects: no recency change, no stats, no removal."""
        node = self._map.get(key)
        if node is None or self._is_expired(node, self._clock()):
            return default
        return node.value

    def ttl_remaining(self, key: K) -> float | None:
        """Return how long ``key`` has left to live, without side effects.

        Returns ``None`` for a live entry that never expires, otherwise the
        remaining time in clock units (always > 0 for a live entry).

        Like :meth:`peek`, this changes neither recency nor statistics and does
        not remove an expired entry.

        Raises:
            KeyError: if the key is absent or already expired.
        """
        node = self._map.get(key)
        now = self._clock()
        if node is None or self._is_expired(node, now):
            raise KeyError(key)
        if node.expires_at is None:
            return None
        return node.expires_at - now

    def put(self, key: K, value: V, ttl: float | None | _Unset = UNSET) -> None:
        """Insert or update ``key``.

        Args:
            ttl: seconds to live. Omit to use the cache default; pass ``None``
                for an entry that never expires.

        Updating an existing key never evicts; it refreshes value, TTL and
        recency. Inserting into a full cache evicts the LRU entry (which may be
        an expired one that was never touched - that is the price of lazy
        expiry).
        """
        effective_ttl = self._resolve_ttl(ttl)
        expires_at = None if effective_ttl is None else self._clock() + effective_ttl

        node = self._map.get(key)
        if node is not None:
            node.value = value
            node.expires_at = expires_at
            self._list.move_to_front(node)
            return

        if len(self._map) >= self._capacity:
            self._evict_one()
        node = Node(key, value, expires_at)
        self._map[key] = node
        self._list.push_front(node)

    def delete(self, key: K) -> bool:
        """Remove ``key``. Return ``True`` only if a live entry was removed."""
        node = self._map.get(key)
        if node is None:
            return False
        if self._is_expired(node, self._clock()):
            self._expire(node)
            return False
        self._unlink(node)
        return True

    def purge_expired(self) -> int:
        """Actively remove every expired entry in O(n); return how many."""
        now = self._clock()
        expired = [n for n in self._list if self._is_expired(n, now)]
        for node in expired:
            self._expire(node)
        return len(expired)

    def clear(self) -> None:
        """Remove all entries (statistics are kept)."""
        self._map.clear()
        self._list.clear()

    def stats(self) -> CacheStats:
        """Return an immutable snapshot of the counters."""
        return CacheStats(
            hits=self._hits,
            misses=self._misses,
            evictions=self._evictions,
            expirations=self._expirations,
            size=len(self._map),
            capacity=self._capacity,
        )

    def reset_stats(self) -> None:
        """Zero all counters."""
        self._hits = self._misses = self._evictions = self._expirations = 0

    def keys(self) -> list[K]:
        """Live keys, most recently used first (snapshot)."""
        return list(self)

    def items(self) -> list[tuple[K, V]]:
        """Live ``(key, value)`` pairs, most recently used first (snapshot)."""
        now = self._clock()
        return [(n.key, n.value) for n in self._list if not self._is_expired(n, now)]

    # ------------------------------------------------------------------ dunders
    def __len__(self) -> int:
        """Stored entries, *including* expired ones not yet purged."""
        return len(self._map)

    def __contains__(self, key: object) -> bool:
        """Membership test: does not change recency or hit/miss counters.

        An expired entry is removed (and counted as an expiration).
        """
        node = self._map.get(key)  # type: ignore[arg-type]
        if node is None:
            return False
        if self._is_expired(node, self._clock()):
            self._expire(node)
            return False
        return True

    def __getitem__(self, key: K) -> V:
        value = self.get(key, _MISSING)
        if value is _MISSING:
            raise KeyError(key)
        return value  # type: ignore[return-value]

    def __setitem__(self, key: K, value: V) -> None:
        self.put(key, value)

    def __delitem__(self, key: K) -> None:
        if not self.delete(key):
            raise KeyError(key)

    def __iter__(self) -> Iterator[K]:
        """Iterate live keys from most to least recently used (on a snapshot)."""
        now = self._clock()
        return iter([n.key for n in self._list if not self._is_expired(n, now)])

    def __repr__(self) -> str:
        return (
            f"LRUCache(capacity={self._capacity}, size={len(self._map)}, "
            f"default_ttl={self._default_ttl})"
        )
