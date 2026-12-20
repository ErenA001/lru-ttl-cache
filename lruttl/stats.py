"""Immutable statistics snapshot for :class:`lruttl.cache.LRUCache`."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CacheStats:
    """Point-in-time counters of a cache.

    Attributes:
        hits: lookups that found a live entry.
        misses: lookups that found nothing (or only an expired entry).
        evictions: entries removed because the cache was full.
        expirations: entries removed because their TTL elapsed.
        size: number of stored entries at snapshot time.
        capacity: maximum number of entries.
    """

    hits: int
    misses: int
    evictions: int
    expirations: int
    size: int
    capacity: int

    @property
    def requests(self) -> int:
        """Total number of counted lookups."""
        return self.hits + self.misses

    @property
    def hit_ratio(self) -> float:
        """``hits / requests``; ``0.0`` when no lookup happened yet."""
        total = self.requests
        return self.hits / total if total else 0.0
