"""Micro-benchmark: LRUCache vs OrderedDict-based LRU vs functools.lru_cache.

Usage::

    python benchmarks/bench.py [--ops 200000] [--keys 5000] [--capacity 500]

The workload is Zipf-like (a few hot keys, a long tail), the usual shape of
real cache traffic. Every implementation sees the same key sequence, so the
hit ratios must match; the interesting number is the throughput.
"""

from __future__ import annotations

import argparse
import functools
import random
import sys
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lruttl import LRUCache  # noqa: E402

DEFAULT_OPS = 200_000
DEFAULT_KEYS = 5_000
DEFAULT_CAPACITY = 500
DEFAULT_REPEATS = 3
DEFAULT_SEED = 42
ZIPF_EXPONENT = 1.0
_MISS: Any = object()


class OrderedDictLRU:
    """The 'standard library' way to write an LRU cache."""

    def __init__(self, capacity: int) -> None:
        self._capacity = capacity
        self._data: OrderedDict[int, int] = OrderedDict()

    def get(self, key: int, default: Any = None) -> Any:
        try:
            self._data.move_to_end(key)
        except KeyError:
            return default
        return self._data[key]

    def put(self, key: int, value: int) -> None:
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = value
        if len(self._data) > self._capacity:
            self._data.popitem(last=False)


def make_workload(ops: int, keys: int, seed: int) -> list[int]:
    rng = random.Random(seed)
    weights = [1.0 / (rank + 1) ** ZIPF_EXPONENT for rank in range(keys)]
    return rng.choices(range(keys), weights=weights, k=ops)


def run_manual(cache: Any, workload: list[int]) -> int:
    """get-then-put-on-miss loop; returns the number of hits."""
    hits = 0
    for key in workload:
        if cache.get(key, _MISS) is _MISS:
            cache.put(key, key)
        else:
            hits += 1
    return hits


def run_functools(capacity: int, workload: list[int]) -> int:
    @functools.lru_cache(maxsize=capacity)
    def identity(key: int) -> int:
        return key

    for key in workload:
        identity(key)
    return identity.cache_info().hits


def best_of(repeats: int, fn: Callable[[], int]) -> tuple[float, int]:
    best = float("inf")
    hits = 0
    for _ in range(repeats):
        start = time.perf_counter()
        hits = fn()
        best = min(best, time.perf_counter() - start)
    return best, hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ops", type=int, default=DEFAULT_OPS)
    parser.add_argument("--keys", type=int, default=DEFAULT_KEYS)
    parser.add_argument("--capacity", type=int, default=DEFAULT_CAPACITY)
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    workload = make_workload(args.ops, args.keys, args.seed)
    contenders: dict[str, Callable[[], int]] = {
        "lruttl.LRUCache": lambda: run_manual(LRUCache(args.capacity), workload),
        "OrderedDict LRU": lambda: run_manual(OrderedDictLRU(args.capacity), workload),
        "functools.lru_cache": lambda: run_functools(args.capacity, workload),
    }

    print(f"ops={args.ops} keys={args.keys} capacity={args.capacity}")
    print(f"{'implementation':<22}{'seconds':>10}{'ops/s':>14}{'hit ratio':>12}")
    ratios = []
    for name, fn in contenders.items():
        seconds, hits = best_of(args.repeats, fn)
        ratio = hits / args.ops
        ratios.append(round(ratio, 9))
        print(f"{name:<22}{seconds:>10.4f}{args.ops / seconds:>14,.0f}{ratio:>12.4f}")
    print("hit ratios consistent:", "yes" if len(set(ratios)) == 1 else "NO")


if __name__ == "__main__":
    main()
