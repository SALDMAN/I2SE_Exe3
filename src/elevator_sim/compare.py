"""Run every algorithm over a grid of scenarios and report the results side by side."""
from __future__ import annotations

import time
from dataclasses import replace

from .allocation import create_allocator
from .config import SimulationConfig, validate_config
from .engine import SimulationEngine

BASELINE = "round_robin"
COLUMNS = [
    ("passengers", "pax"), ("elevators", "elev"), ("seed", "seed"), ("algorithm", "algorithm"),
    ("avg_passenger_wait_s", "avg/passenger s"), ("mean_call_wait_s", "mean/call s"),
    ("p95_call_wait_s", "p95 s"), ("max_call_wait_s", "max s"), ("finished", "done"),
    ("wall_s", "wall s"), ("gain_pct", "gain %"),
]


def _run_one(cfg: SimulationConfig) -> dict:
    started = time.time()
    engine = SimulationEngine(cfg, create_allocator(cfg.allocator_method, cfg))
    engine.run_until(cfg.duration_ms)
    engine.drain()
    s = engine.run_summary()
    mean = s["passenger_mean_ms"]
    return {
        "passengers": cfg.passenger_count, "elevators": cfg.elevator_count, "seed": cfg.seed,
        "algorithm": cfg.allocator_method,
        "avg_passenger_wait_s": None if mean is None else mean / 1000,
        "mean_call_wait_s": s["mean_ms"] / 1000, "p95_call_wait_s": s["p95_ms"] / 1000,
        "max_call_wait_s": s["max_ms"] / 1000, "finished": s["passengers_finished"],
        "total": s["passenger_total"], "wall_s": time.time() - started, "gain_pct": None,
    }


def run_compare(
    cfg: SimulationConfig, algorithms: list[str], seeds: list[int],
    passenger_counts: list[int], elevator_counts: list[int],
) -> list[dict]:
    keys = [BASELINE] + [a for a in algorithms if a != BASELINE]
    rows: list[dict] = []
    for n in passenger_counts:
        for ev in elevator_counts:
            for seed in seeds:
                base_row = None
                for key in keys:
                    run_cfg = replace(cfg, passenger_count=n, elevator_count=ev, seed=seed, allocator_method=key)
                    validate_config(run_cfg)
                    row = _run_one(run_cfg)
                    if key == BASELINE:
                        base_row = row
                    else:
                        b, x = base_row["avg_passenger_wait_s"], row["avg_passenger_wait_s"]
                        if b and x is not None:
                            row["gain_pct"] = 100 * (b - x) / b
                    rows.append(row)
    return rows


def _cell(value) -> str:
    if value is None:
        return "-"
    return f"{value:.1f}" if isinstance(value, float) else str(value)


def format_table(rows: list[dict]) -> str:
    table = [[h for _, h in COLUMNS]] + [[_cell(r[k]) for k, _ in COLUMNS] for r in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(COLUMNS))]
    lines = ["  ".join(c.rjust(w) if i != 3 else c.ljust(w) for i, (c, w) in enumerate(zip(line, widths))) for line in table]
    gains: dict[str, list[float]] = {}
    for r in rows:
        if r["gain_pct"] is not None:
            gains.setdefault(r["algorithm"], []).append(r["gain_pct"])
    for alg, values in gains.items():
        lines.append(f"average gain of {alg} over {BASELINE}: {sum(values) / len(values):.1f}% over {len(values)} scenarios")
    return "\n".join(lines)


def write_compare_csv(rows: list[dict], path: str) -> None:
    keys = [k for k, _ in COLUMNS] + ["total"]
    lines = [",".join(keys)]
    for r in rows:
        lines.append(",".join("" if r[k] is None else (f"{r[k]:.3f}" if isinstance(r[k], float) else str(r[k])) for k in keys))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")
