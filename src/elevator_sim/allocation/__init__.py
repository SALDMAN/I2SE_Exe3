"""Allocation algorithms and a small registry keyed by config name."""
from __future__ import annotations

from typing import Callable, NamedTuple

from ..config import SimulationConfig
from .base import Allocator
from .eta import EtaAllocator
from .marginal import MarginalCostAllocator
from .round_robin import RoundRobinAllocator


def _round_robin(cfg: SimulationConfig | None) -> Allocator:
    return RoundRobinAllocator()


def _smart_eta(cfg: SimulationConfig | None) -> Allocator:
    if cfg is None:
        raise ValueError("allocator.method: 'smart_eta' needs the simulation config")
    return EtaAllocator(cfg)


def _smart(cfg: SimulationConfig | None) -> Allocator:
    if cfg is None:
        raise ValueError("allocator.method: 'smart' needs the simulation config")
    return MarginalCostAllocator(cfg)


_REGISTRY: dict[str, Callable[[SimulationConfig | None], Allocator]] = {
    "round_robin": _round_robin,
    "smart_eta": _smart_eta,
    "smart": _smart,
}
_LABELS = (("round_robin", "Stupid"), ("smart_eta", "Smart v1"), ("smart", "Smart v2"))


class AlgorithmOption(NamedTuple):
    key: str
    label: str
    available: bool  # False until an allocator is registered under the key


def algorithm_options() -> list[AlgorithmOption]:
    return [AlgorithmOption(key, label, key in _REGISTRY) for key, label in _LABELS]


def create_allocator(name: str, cfg: SimulationConfig | None = None) -> Allocator:
    try:
        factory = _REGISTRY[name]
    except KeyError:
        known = ", ".join(sorted(_REGISTRY))
        raise ValueError(f"allocator.method: unknown allocator {name!r} (known: {known})") from None
    return factory(cfg)
