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
    p.add_argument("--algorithm", help="allocation algorithm: round_robin (stupid) or smart")
    p.add_argument("--seed", type=int, help="random seed")
    p.add_argument("--passengers", type=int, help="number of scheduled passengers (0, or 10 to 500)")
    return p


def run_headless(cfg: SimulationConfig, out_path: str) -> dict:
    engine = SimulationEngine(cfg, create_allocator(cfg.allocator_method, cfg))
    try:
        engine.run_until(cfg.duration_ms)
        engine.drain()
    finally:
        write_csv(engine.served(), out_path)  # keep what was served even if the run fails
    return engine.run_summary()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.duration_s is not None:
            cfg = replace(cfg, duration_ms=math.floor(args.duration_s * 1000 + 0.5))
        if args.seed is not None:
            cfg = replace(cfg, seed=args.seed)
        if args.passengers is not None:
            check_passenger_count(args.passengers)
            cfg = replace(cfg, passenger_count=args.passengers)
        if args.algorithm is not None:
            cfg = replace(cfg, allocator_method=args.algorithm)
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
