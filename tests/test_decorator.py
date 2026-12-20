import pytest

from lruttl import CacheInfo, cached


def test_memoizes_and_reports_info():
    calls = []

    @cached(maxsize=4)
    def square(x):
        calls.append(x)
        return x * x

    assert square(3) == 9
    assert square(3) == 9
    assert calls == [3]
    assert square.cache_info() == CacheInfo(hits=1, misses=1, maxsize=4, currsize=1)


def test_lru_eviction_in_decorator():
    calls = []

    @cached(maxsize=2)
    def f(x):
        calls.append(x)
        return x

    f(1)
    f(2)
    f(1)
    f(3)  # evicts 2
    f(2)  # recomputed
    assert calls == [1, 2, 3, 2]


def test_keyword_order_does_not_matter():
    calls = []

    @cached(maxsize=4)
    def f(a, b):
        calls.append((a, b))
        return a + b

    f(a=1, b=2)
    f(b=2, a=1)
    assert len(calls) == 1


def test_typed_flag():
    calls = []

    @cached(maxsize=4, typed=True)
    def typed(x):
        calls.append(x)

    @cached(maxsize=4)
    def untyped(x):
        calls.append(x)

    typed(1)
    typed(1.0)
    assert len(calls) == 2
    calls.clear()
    untyped(1)
    untyped(1.0)
    assert len(calls) == 1


def test_ttl_expiry_with_fake_clock(clock):
    calls = []

    @cached(maxsize=2, ttl=10, clock=clock)
    def f(x):
        calls.append(x)
        return x

    f(1)
    clock.advance(9)
    f(1)
    assert len(calls) == 1
    clock.advance(1)
    f(1)
    assert len(calls) == 2


def test_unhashable_arguments_raise_clear_error():
    @cached(maxsize=2)
    def f(x):
        return x

    with pytest.raises(TypeError, match="hashable"):
        f([1, 2])


def test_none_results_are_cached():
    calls = []

    @cached(maxsize=2)
    def f():
        calls.append(1)
        return None

    f()
    f()
    assert len(calls) == 1


def test_exceptions_are_not_cached():
    calls = []

    @cached(maxsize=2)
    def f():
        calls.append(1)
        raise ValueError("boom")

    for _ in range(2):
        with pytest.raises(ValueError):
            f()
    assert len(calls) == 2


def test_cache_clear_resets_everything():
    calls = []

    @cached(maxsize=2)
    def f(x):
        calls.append(x)
        return x

    f(1)
    f.cache_clear()
    assert f.cache_info() == CacheInfo(0, 0, 2, 0)
    f(1)
    assert len(calls) == 2


def test_wraps_metadata_and_bare_usage_error():
    @cached(maxsize=2)
    def documented(x):
        """Doc."""
        return x

    assert documented.__name__ == "documented"
    assert documented.__doc__ == "Doc."
    assert documented.__wrapped__(5) == 5
    with pytest.raises(TypeError, match="parentheses"):
        cached(lambda x: x)  # type: ignore[arg-type]


def test_invalid_maxsize_is_reported():
    with pytest.raises(ValueError):
        cached(maxsize=0)(lambda: None)
