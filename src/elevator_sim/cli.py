"""Command line: GUI by default, --headless for a window-free run."""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import replace

from .allocation import create_allocator
from .config import ConfigError, SimulationConfig, load_config
from .engine import SimulationEngine
from .output import write_csv


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="elevator_sim", description="Elevator simulation")
    p.add_argument("--headless", action="store_true", help="run without a window")
    p.add_argument("--config", help="JSON file overriding the default parameters")
    p.add_argument("--out", default="results.csv", help="result CSV path")
    p.add_argument("--duration-s", type=float, help="run length in seconds")
    p.add_argument("--seed", type=int, help="random seed")
    return p


def run_headless(cfg: SimulationConfig, out_path: str) -> dict:
    engine = SimulationEngine(cfg, create_allocator(cfg.allocator_method))
    engine.run_until(cfg.duration_ms)
    engine.drain()
    write_csv(engine.served(), out_path)
    return engine.metrics.summary()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.duration_s is not None:
            cfg = replace(cfg, duration_ms=math.floor(args.duration_s * 1000 + 0.5))
        if args.seed is not None:
            cfg = replace(cfg, seed=args.seed)
        create_allocator(cfg.allocator_method)  # fail early on an unknown method
        if args.headless:
            summary = run_headless(cfg, args.out)
            print(
                f"served {summary['count']} calls, mean wait {summary['mean_ms'] / 1000:.1f} s, "
                f"max wait {summary['max_ms'] / 1000:.1f} s -> {args.out}"
            )
        else:
            from .gui import run_gui  # imported here so headless never needs pygame

            run_gui(cfg, args.out)
    except (ConfigError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0
