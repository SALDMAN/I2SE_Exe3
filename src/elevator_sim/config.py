"""Simulation parameters: defaults in code, optional JSON override."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace


class ConfigError(ValueError):
    """Raised for an invalid config file; the message names the field."""


@dataclass(frozen=True)
class SimulationConfig:
    seed: int
    floors: int
    floor_height_m: float
    elevator_count: int
    max_speed_mps: float
    acceleration_mps2: float
    start_floor: int
    open_ms: int
    close_ms: int
    min_dwell_ms: int
    transfer_ms: int
    calls_per_minute: float
    duration_ms: int
    speed: float
    step_ms: int = 50
    allocator_method: str = "round_robin"
    elevator_capacity: int = 5
    passenger_count: int = 50
    min_moves: int = 2
    max_moves: int = 6
    min_delay_ms: int = 60_000
    max_delay_ms: int = 600_000
    max_start_delay_ms: int = 10000


def default_config() -> SimulationConfig:
    return SimulationConfig(
        seed=42, floors=16, floor_height_m=3.0, elevator_count=4,
        max_speed_mps=2.0, acceleration_mps2=1.0, start_floor=0,
        open_ms=2000, close_ms=2000, min_dwell_ms=2000, transfer_ms=1000,
        calls_per_minute=0.0, duration_ms=3_600_000, speed=1.0,
    )


def check_passenger_count(count: int) -> None:
    if count != 0 and not 10 <= count <= 500:
        raise ConfigError(f"passengers.count: must be 0 or between 10 and 500, got {count!r}")


def _to_ms(seconds: float) -> int:
    return math.floor(seconds * 1000 + 0.5)


# json section -> key -> (field, kind, minimum, convert)
# kind: "int" | "num" | "str"; minimum is inclusive (None = no check).
_SPEC = {
    "seed": None,  # top-level int, handled below
    "building": {
        "floors": ("floors", "int", 2, None),
        "floor_height_m": ("floor_height_m", "num", 0.0001, None),
    },
    "elevators": {
        "count": ("elevator_count", "int", 1, None),
        "max_speed_mps": ("max_speed_mps", "num", 0.0001, None),
        "acceleration_mps2": ("acceleration_mps2", "num", 0.0001, None),
        "start_floor": ("start_floor", "int", 0, None),
        "capacity": ("elevator_capacity", "int", 1, None),
    },
    "doors": {
        "open_s": ("open_ms", "num", 0, _to_ms),
        "close_s": ("close_ms", "num", 0, _to_ms),
        "min_dwell_s": ("min_dwell_ms", "num", 0, _to_ms),
        "transfer_per_passenger_s": ("transfer_ms", "num", 0, _to_ms),
    },
    "traffic": {"calls_per_minute": ("calls_per_minute", "num", 0, None)},
    "run": {
        "duration_s": ("duration_ms", "num", 0, _to_ms),
        "speed": ("speed", "num", 0.0001, None),
    },
    "passengers": {
        "count": ("passenger_count", "int", 0, None),
        "min_moves": ("min_moves", "int", 2, None),
        "max_moves": ("max_moves", "int", 2, None),
        "min_delay_s": ("min_delay_ms", "num", 0, _to_ms),
        "max_delay_s": ("max_delay_ms", "num", 0, _to_ms),
        "max_start_delay_s": ("max_start_delay_ms", "num", 0, _to_ms),
    },
    "allocator": {"method": ("allocator_method", "str", None, None)},
}


def _check(name: str, value, kind: str, minimum):
    if kind == "int":
        ok = isinstance(value, int) and not isinstance(value, bool)
    elif kind == "num":
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    else:
        ok = isinstance(value, str)
    if not ok:
        raise ConfigError(f"{name}: expected {kind}, got {value!r}")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{name}: must be at least {minimum}, got {value!r}")


def load_config(path: str | None) -> SimulationConfig:
    cfg = default_config()
    if path is None:
        return cfg
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise ConfigError(f"cannot read {path}: {e}") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError("top level must be an object")
    changes: dict = {}
    for key, value in data.items():
        if key not in _SPEC:
            raise ConfigError(f"unknown key: {key}")
        if key == "seed":
            _check("seed", value, "int", None)
            changes["seed"] = value
            continue
        if not isinstance(value, dict):
            raise ConfigError(f"{key}: expected an object")
        for sub, subval in value.items():
            name = f"{key}.{sub}"
            if sub not in _SPEC[key]:
                raise ConfigError(f"unknown key: {name}")
            field, kind, minimum, convert = _SPEC[key][sub]
            _check(name, subval, kind, minimum)
            changes[field] = convert(subval) if convert else subval
    cfg = replace(cfg, **changes)
    check_passenger_count(cfg.passenger_count)
    if cfg.max_moves < cfg.min_moves:
        raise ConfigError(
            f"passengers.max_moves: must be at least passengers.min_moves "
            f"({cfg.min_moves}), got {cfg.max_moves!r}"
        )
    if cfg.max_delay_ms < cfg.min_delay_ms:
        raise ConfigError(
            f"passengers.max_delay_s: must be at least passengers.min_delay_s "
            f"({cfg.min_delay_ms / 1000:g}), got {cfg.max_delay_ms / 1000:g}"
        )
    if cfg.start_floor >= cfg.floors:
        raise ConfigError(
            f"elevators.start_floor: must be below building.floors ({cfg.floors}), "
            f"got {cfg.start_floor}"
        )
    return cfg
