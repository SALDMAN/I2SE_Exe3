"""The start screen's form: typed text in, a validated SimulationConfig out. No pygame."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .allocation import algorithm_options
from .config import (
    MAX_ELEVATORS, MAX_PASSENGERS, ConfigError, SimulationConfig, check_passenger_count, effective_delay_ms, validate_config,
)


class FormError(ValueError):
    """A form value is not acceptable; the message names the field."""


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    kind: str  # "int" | "num"
    minimum: float | None
    maximum: float | None
    exclusive_min: bool = False


FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("passengers", "Passengers", "int", 0, MAX_PASSENGERS),
    FieldSpec("moves", "Tasks per schedule", "int", 2, 100),
    FieldSpec("delay_s", "Delay between moves (s)", "num", 0, None),
    FieldSpec("floors", "Floors", "int", 2, 64),
    FieldSpec("day_s", "Day length (s)", "num", 0, None, exclusive_min=True),
    FieldSpec("elevators", "Elevators", "int", 1, MAX_ELEVATORS),
    FieldSpec("capacity", "Passengers per elevator", "int", 1, 20),
    FieldSpec("speed_mps", "Top speed (m/s)", "num", 0, 10, exclusive_min=True),
    FieldSpec("accel_mps2", "Acceleration (m/s²)", "num", 0, 10, exclusive_min=True),
    FieldSpec("seed", "Seed", "int", None, None),
)


def _show(x: float) -> str:
    return f"{x:g}"


def _parse(spec: FieldSpec, text: str) -> float:
    try:
        value = int(text.strip()) if spec.kind == "int" else float(text.strip())
    except ValueError:
        raise FormError(f"{spec.label}: expected {'a whole number' if spec.kind == 'int' else 'a number'}") from None
    if spec.minimum is not None and (value <= spec.minimum if spec.exclusive_min else value < spec.minimum):
        raise FormError(f"{spec.label}: must be {'above' if spec.exclusive_min else 'at least'} {_show(spec.minimum)}")
    if spec.maximum is not None and value > spec.maximum:
        raise FormError(f"{spec.label}: must be at most {_show(spec.maximum)}")
    return value


class StartForm:
    def __init__(self, base: SimulationConfig, algorithm: str = "round_robin") -> None:
        self.base = base
        self.algorithm = algorithm
        self.parking = base.parking == "lobby"
        self.rush = base.pattern == "rush"
        self.reassign = base.reassign
        self.values: dict[str, str] = {
            "passengers": str(base.passenger_count),
            "moves": str(base.moves),
            "delay_s": _show(base.delay_ms / 1000),
            "floors": str(base.floors),
            "day_s": _show(base.duration_ms / 1000),
            "elevators": str(base.elevator_count),
            "capacity": str(base.elevator_capacity),
            "speed_mps": _show(base.max_speed_mps),
            "accel_mps2": _show(base.acceleration_mps2),
            "seed": str(base.seed),
        }

    def set_value(self, key: str, text: str) -> None:
        if key not in self.values:
            raise KeyError(key)
        self.values[key] = text

    def build(self) -> SimulationConfig:
        parsed = {f.key: _parse(f, self.values[f.key]) for f in FIELDS}
        if not any(o.key == self.algorithm and o.available for o in algorithm_options()):
            raise FormError(f"Algorithm: {self.algorithm!r} is not available yet")
        try:
            check_passenger_count(int(parsed["passengers"]))
        except ConfigError:
            raise FormError(f"{FIELDS[0].label}: must be 0 or between 10 and {MAX_PASSENGERS}") from None
        cfg = replace(
            self.base,
            passenger_count=int(parsed["passengers"]),
            moves=int(parsed["moves"]),
            delay_ms=round(parsed["delay_s"] * 1000),
            floors=int(parsed["floors"]),
            duration_ms=round(parsed["day_s"] * 1000),
            elevator_count=int(parsed["elevators"]),
            elevator_capacity=int(parsed["capacity"]),
            max_speed_mps=parsed["speed_mps"],
            acceleration_mps2=parsed["accel_mps2"],
            seed=int(parsed["seed"]),
            allocator_method=self.algorithm,
            parking="lobby" if self.parking else "none",
            pattern="rush" if self.rush else "burst",
            reassign=self.reassign,
        )
        try:
            validate_config(cfg)
        except ConfigError as e:
            raise FormError(str(e)) from None
        return cfg

    def delay_note(self) -> str | None:
        """Shown when the delay was shortened to fit the day; None if it fits or the form is invalid."""
        try:
            cfg = self.build()
        except FormError:
            return None
        used = effective_delay_ms(cfg)
        return f"delay used: {_show(used / 1000)} s" if used < cfg.delay_ms else None
