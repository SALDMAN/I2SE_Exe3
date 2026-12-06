"""Allocation algorithms and a small registry keyed by config name."""
from __future__ import annotations

from .base import Allocator
from .round_robin import RoundRobinAllocator

_REGISTRY: dict[str, type[Allocator]] = {"round_robin": RoundRobinAllocator}


def create_allocator(name: str) -> Allocator:
    try:
        return _REGISTRY[name]()
    except KeyError:
        known = ", ".join(sorted(_REGISTRY))
        raise ValueError(f"allocator.method: unknown allocator {name!r} (known: {known})") from None
