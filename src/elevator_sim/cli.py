"""Command line: GUI by default, --headless for a window-free run."""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import replace

from .allocation import create_allocator
from .config import (
    ConfigError, SimulationConfig, check_passenger_count, effective_delay_ms, load_config,
)
from .engine import SimulationEngine
from .output import write_csv


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="elevator_sim", description="Elevator simulation")
    p.add_argument("--headless", action="store_true", help="run without a window")
    p.add_argument("--config", help="JSON file overriding the default parameters")
    p.add_argument("--out", help="result CSV path (default: results.csv headless, a new file per GUI run)")
    p.add_argument("--duration-s", type=float, help="run length in seconds")
    p.add_argument("--algorithm", help="allocation algorithm: round_robin (stupid), smart_eta (smart v1) or smart (smart v2)")
    p.add_argument("--reassign", action="store_true", help="let waiting calls move to a better car (smart algorithms)")
    p.add_argument("--pattern", help="passenger traffic: burst (everyone at once) or rush (morning, lunch, evening peaks)")
    p.add_argument("--parking", help="idle cars: none (stay put) or lobby (drive to floor 0)")
    p.add_argument("--compare", action="store_true", help="run every algorithm over a grid and print a table (headless)")
    p.add_argument("--algorithms", help="with --compare: comma-separated algorithm keys (default: all)")
    p.add_argument("--seeds", help="with --compare: comma-separated seeds (default 42,7)")
    p.add_argument("--passengers-list", help="with --compare: comma-separated passenger counts (default 50,100,200,300)")
    p.add_argument("--elevators-list", help="with --compare: comma-separated elevator counts (default: the config's)")
    p.add_argument("--max-speed", type=float, help="elevator top speed in m/s (above 0)")
    p.add_argument("--acceleration", type=float, help="elevator acceleration in m/s^2 (above 0)")
    p.add_argument("--seed", type=int, help="random seed")
    p.add_argument("--passengers", type=int, help="number of scheduled passengers (0, or 10 to 20000)")
    return p


def run_headless(cfg: SimulationConfig, out_path: str) -> dict:
    engine = SimulationEngine(cfg, create_allocator(cfg.allocator_method, cfg))
    try:
        engine.run_until(cfg.duration_ms)
        engine.drain()
    finally:
        write_csv(engine.served(), out_path)  # keep what was served even if the run fails
    return engine.run_summary()


def _int_list(option: str, text: str | None, default: list[int]) -> list[int]:
    if text is None:
        return default
    try:
        values = [int(x) for x in text.split(",")]
    except ValueError:
        raise ValueError(f"{option}: expected comma-separated whole numbers, got {text!r}") from None
    return values


def _run_compare(args, cfg: SimulationConfig) -> int:
    from .allocation import algorithm_options
    from .compare import format_table, run_compare, write_compare_csv

    known = [o.key for o in algorithm_options() if o.available]
    algorithms = known if args.algorithms is None else args.algorithms.split(",")
    for a in algorithms:
        if a not in known:
            raise ValueError(f"--algorithms: unknown algorithm {a!r} (known: {', '.join(known)})")
    seeds = _int_list("--seeds", args.seeds, [42, 7])
    counts = _int_list("--passengers-list", args.passengers_list, [50, 100, 200, 300])
    elevators = _int_list("--elevators-list", args.elevators_list, [cfg.elevator_count])
    for n in counts:
        check_passenger_count(n)
    for n in elevators:
        if n < 1:
            raise ValueError(f"--elevators-list: elevator counts must be at least 1, got {n}")
    rows = run_compare(cfg, algorithms, seeds, counts, elevators)
    print(format_table(rows))
    if args.out:
        write_compare_csv(rows, args.out)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.duration_s is not None:
            cfg = replace(cfg, duration_ms=math.floor(args.duration_s * 1000 + 0.5))
        if args.reassign:
            cfg = replace(cfg, reassign=True)
        if args.pattern is not None:
            if args.pattern not in ("burst", "rush"):
                raise ValueError(f"--pattern: expected burst or rush, got {args.pattern!r}")
            cfg = replace(cfg, pattern=args.pattern)
        if args.parking is not None:
            if args.parking not in ("none", "lobby"):
                raise ValueError(f"--parking: expected none or lobby, got {args.parking!r}")
            cfg = replace(cfg, parking=args.parking)
        for flag, value, field in (("--max-speed", args.max_speed, "max_speed_mps"), ("--acceleration", args.acceleration, "acceleration_mps2")):
            if value is not None:
                if not value > 0:
                    raise ValueError(f"{flag}: must be above 0, got {value}")
                cfg = replace(cfg, **{field: value})
        if args.seed is not None:
            cfg = replace(cfg, seed=args.seed)
        if args.passengers is not None:
            check_passenger_count(args.passengers)
            cfg = replace(cfg, passenger_count=args.passengers)
        if args.algorithm is not None:
            cfg = replace(cfg, allocator_method=args.algorithm)
        if args.compare:
            return _run_compare(args, cfg)
        create_allocator(cfg.allocator_method, cfg)  # fail early on an unknown method
        if args.headless:
            used = effective_delay_ms(cfg)
            if used < cfg.delay_ms:
                print(f"note: delay shortened to {used / 1000:g} s to fit the day")
            summary = run_headless(cfg, args.out or "results.csv")
            print(
                f"served {summary['count']} calls, mean wait {summary['mean_ms'] / 1000:.1f} s, "
                f"max wait {summary['max_ms'] / 1000:.1f} s, "
                f"{summary['passengers_finished']}/{summary['passenger_total']} passengers -> {args.out or 'results.csv'}"
            )
        else:
            from .gui import run_gui  # imported here so headless never needs pygame

            run_gui(cfg, args.out)
    except (ConfigError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
