"""LRUTTL: a from-scratch LRU cache with optional per-entry TTL.

Public API:

* :class:`LRUCache` - the cache data structure.
* :class:`CacheStats` - immutable statistics snapshot.
* :func:`cached` - memoization decorator built on top of :class:`LRUCache`.
* :class:`CacheInfo` - ``functools``-style info tuple returned by ``cache_info()``.
"""

from .cache import UNSET, LRUCache
from .decorator import CacheInfo, cached
from .stats import CacheStats

__all__ = [
    "UNSET",
    "CacheInfo",
    "CacheStats",
    "LRUCache",
    "cached",
]

__version__ = "0.1.0"
