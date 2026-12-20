# lru-ttl-cache (`lruttl`)

A from-scratch Python **LRU cache** built on a hash map and a hand-written doubly linked list, with **O(1)** `get` / `put` / `delete`, optional **per-entry TTL**, hit/miss statistics and a `@cached` memoization decorator. No `collections.OrderedDict` is used inside the library.

## Features

- O(1) `get`, `put`, `delete` (dict + doubly linked list with sentinel nodes)
- Automatic eviction of the least recently used entry when full
- Optional TTL (cache-wide default, overridable per entry); lazy expiry on access plus an explicit `purge_expired()`
- `ttl_remaining(key)` to inspect how long an entry has left, without side effects
- Injectable clock, so time-based tests are deterministic and never `sleep`
- Statistics: hits, misses, evictions, expirations, hit ratio
- `@cached(maxsize, ttl)` decorator with `cache_info()` / `cache_clear()`
- Pythonic API: `len`, `in`, `[]`, `del`, iteration (most recent first), generics and type hints
- Clear errors for invalid capacity / TTL
- Tests include a randomized comparison against an `OrderedDict` reference model
- Benchmark against `functools.lru_cache` and an `OrderedDict` implementation

## Architecture

```mermaid
flowchart LR
    subgraph LRUCache
        MAP["dict: key -> Node"]
        LIST["DoublyLinkedList<br/>head(sentinel) <-> MRU ... LRU <-> tail(sentinel)"]
        CLK["clock() injectable"]
        CNT["counters: hits / misses / evictions / expirations"]
    end
    CLIENT["caller"] -->|get / put / delete| LRUCache
    MAP -->|O(1) find node| LIST
    LIST -->|pop_back = evict LRU| MAP
    CLK -->|expires_at check| LRUCache
    DEC["@cached decorator"] -->|make_key + get/put| LRUCache
    LRUCache --> STATS["CacheStats (frozen snapshot)"]
```

| Module | Responsibility |
| --- | --- |
| `lruttl/linked_list.py` | `Node` and `DoublyLinkedList` with sentinels |
| `lruttl/cache.py` | `LRUCache`: map + list + TTL + counters |
| `lruttl/stats.py` | `CacheStats` immutable snapshot |
| `lruttl/decorator.py` | `cached`, `make_key`, `CacheInfo` |

## Installation

Requires Python 3.11+. There are no runtime dependencies.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt   # nothing to install, kept for convention
pip install -e .                  # optional; tests work without it
```

## Usage

```python
from lruttl import LRUCache, cached

cache = LRUCache(capacity=2, ttl=60)       # entries live 60 s by default
cache.put("a", 1)
cache["b"] = 2
cache.put("session", "token", ttl=5)       # per-entry TTL
cache.put("pinned", "x", ttl=None)         # never expires
cache.get("a")                             # 1 (and "a" is now most recent)
list(cache)                                # keys, most recent first
cache.stats().hit_ratio                    # e.g. 1.0

# How long does an entry have left? (no side effects: recency and stats untouched)
cache.ttl_remaining("session")             # e.g. 4.98 seconds
cache.ttl_remaining("pinned")              # None -> never expires
# Raises KeyError if the key is absent or already expired.

# Deterministic time in tests:
class Clock:
    now = 0.0
    def __call__(self): return self.now

clock = Clock()
c = LRUCache(10, ttl=10, clock=clock)
c.put("k", "v")
clock.now = 4
assert c.ttl_remaining("k") == 6
clock.now = 10                             # exactly at the deadline -> expired
assert c.get("k") is None

@cached(maxsize=256, ttl=30)
def fetch(user_id: int) -> dict: ...

fetch.cache_info()    # CacheInfo(hits=..., misses=..., maxsize=256, currsize=...)
fetch.cache_clear()
```

Semantics worth knowing:

- An entry is expired when `clock() >= stored_at + ttl`.
- Reads do not extend a TTL; writing the key again does.
- `peek`, `in` and `ttl_remaining` never change recency or hit/miss counters. (`in` and `get` remove an expired entry they touch; `peek` and `ttl_remaining` do not.)
- Expiry is lazy: `len(cache)` counts expired-but-untouched entries until they are accessed, evicted or purged via `purge_expired()`.
- The cache is not thread-safe.

## Tests

```bash
python -m pytest -q
```

## Benchmark

```bash
python benchmarks/bench.py --ops 200000 --keys 5000 --capacity 500
```

The pure-Python cache is expected to be slower than the C implementation of `functools.lru_cache`; the point is to compare it with the `OrderedDict` approach and to see that all three give identical hit ratios.

## License

MIT
