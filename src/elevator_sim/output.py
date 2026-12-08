"""Result CSV: one row per served call."""
from __future__ import annotations

import os
from datetime import datetime

from .models import ServedCall

HEADER = "id,call_time,src,dst,elevator_id,arrival_time,waiting_time,passenger_id,leg"


def _sec(ms: int) -> str:
    return f"{ms / 1000:.1f}"


def write_csv(served: list[ServedCall], path: str) -> None:
    lines = [HEADER]
    for s in sorted(served, key=lambda s: s.call.id):
        c = s.call
        lines.append(
            f"{c.id},{_sec(c.time_ms)},{c.src},{c.dst},{s.elevator_id},"
            f"{_sec(s.arrival_ms)},{_sec(s.waiting_ms)},{c.passenger_id},{c.leg}"
        )
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")


def result_path(algorithm_key: str, now: datetime) -> str:
    """A fresh CSV name per GUI run, so a later run never overwrites an earlier one."""
    return f"results_{algorithm_key}_{now:%Y%m%d-%H%M%S}.csv"


def unique_path(path: str) -> str:
    """path, or path with -2, -3, ... before the extension if that file already exists."""
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{stem}-{n}{ext}"):
        n += 1
    return f"{stem}-{n}{ext}"
