"""Reference indexes scoped to one synchronous battle refresh.

A refresh treats its input reference catalogs as read-only. Outside that
scope helpers retain their original fresh-read behavior. No Journey or
battle-state data is cached, and the scope is discarded even on exceptions.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

_cache = ContextVar('battle_reference_cache', default=None)


@contextmanager
def battle_reference_scope():
    token = _cache.set({})
    try:
        yield
    finally:
        _cache.reset(token)


def scoped_battle_references(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        with battle_reference_scope():
            return func(*args, **kwargs)
    return wrapped


def reference_type_chart(loader):
    cache = _cache.get()
    if cache is None:
        return loader()
    key = ('type_chart', loader)
    if key not in cache:
        cache[key] = loader()
    return cache[key]


def move_reference_lookup(moves_data):
    if moves_data is None:
        return {}
    cache = _cache.get()
    if cache is None:
        return {m.get('Move'): m for m in moves_data if m.get('Move')}
    key = ('moves', id(moves_data))
    if key not in cache:
        # Retain the original catalog, preventing id reuse inside the scope.
        cache[key] = (moves_data, {m.get('Move'): m for m in moves_data if m.get('Move')})
    return cache[key][1]
