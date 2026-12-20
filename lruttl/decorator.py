"""``@cached`` - memoization decorator backed by :class:`LRUCache`."""

from __future__ import annotations

import functools
import time
from operator import itemgetter
from typing import Any, Callable, Hashable, NamedTuple, TypeVar

from .cache import Clock, LRUCache

F = TypeVar("F", bound=Callable[..., Any])

_MISSING: Any = object()
_KWARG_MARK: Any = object()  # separates positional from keyword parts of a key


class CacheInfo(NamedTuple):
    """Same shape as :func:`functools.lru_cache`'s ``cache_info()``."""

    hits: int
    misses: int
    maxsize: int
    currsize: int


def make_key(
    args: tuple[Any, ...], kwargs: dict[str, Any], typed: bool = False
) -> Hashable:
    """Build a hashable cache key from call arguments.

    Keyword arguments are sorted by name so ``f(a=1, b=2) == f(b=2, a=1)``.
    With ``typed=True`` argument types are part of the key (``1`` != ``1.0``).

    Raises:
        TypeError: if any argument is unhashable.
    """
    key: tuple[Any, ...] = args
    sorted_kwargs: tuple[tuple[str, Any], ...] = ()
    if kwargs:
        sorted_kwargs = tuple(sorted(kwargs.items(), key=itemgetter(0)))
        key += (_KWARG_MARK,) + sorted_kwargs
    if typed:
        key += tuple(type(a) for a in args)
        key += tuple(type(v) for _, v in sorted_kwargs)
    try:
        hash(key)
    except TypeError as exc:
        raise TypeError(f"@cached requires hashable arguments: {exc}") from exc
    return key


def cached(
    maxsize: int = 128,
    ttl: float | None = None,
    *,
    clock: Clock = time.monotonic,
    typed: bool = False,
) -> Callable[[F], F]:
    """Memoize a function with an LRU cache and optional TTL.

    Usage::

        @cached(maxsize=256, ttl=30)
        def fetch(user_id): ...

        fetch.cache_info()   # CacheInfo(hits=..., misses=..., ...)
        fetch.cache_clear()

    Results (including ``None``) are cached; exceptions are not.
    """
    if callable(maxsize):
        raise TypeError("use @cached(...) with parentheses, e.g. @cached(maxsize=128)")

    def decorator(func: F) -> F:
        cache: LRUCache[Hashable, Any] = LRUCache(maxsize, ttl, clock)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = make_key(args, kwargs, typed)
            value = cache.get(key, _MISSING)
            if value is _MISSING:
                value = func(*args, **kwargs)
                cache.put(key, value)
            return value

        def cache_info() -> CacheInfo:
            s = cache.stats()
            return CacheInfo(s.hits, s.misses, cache.capacity, s.size)

        def cache_clear() -> None:
            cache.clear()
            cache.reset_stats()

        wrapper.cache_info = cache_info  # type: ignore[attr-defined]
        wrapper.cache_clear = cache_clear  # type: ignore[attr-defined]
        wrapper.cache = cache  # type: ignore[attr-defined]
        return wrapper  # type: ignore[return-value]

    return decorator
