"""Allocation algorithms and a small registry keyed by config name."""
from __future__ import annotations

from typing import NamedTuple

from .base import Allocator
from .round_robin import RoundRobinAllocator

_REGISTRY: dict[str, type[Allocator]] = {"round_robin": RoundRobinAllocator}

_LABELS = (("round_robin", "Stupid"), ("smart", "Smart"))


class AlgorithmOption(NamedTuple):
    key: str
    label: str
    available: bool  # False until an allocator is registered under the key


def algorithm_options() -> list[AlgorithmOption]:
    return [AlgorithmOption(key, label, key in _REGISTRY) for key, label in _LABELS]


def create_allocator(name: str) -> Allocator:
    try:
        return _REGISTRY[name]()
    except KeyError:
        known = ", ".join(sorted(_REGISTRY))
        raise ValueError(f"allocator.method: unknown allocator {name!r} (known: {known})") from None
