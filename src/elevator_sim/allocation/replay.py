"""Replay one elevator's future with the real elevator rules (see elevator.py)."""
from __future__ import annotations

from ..config import SimulationConfig
from ..models import Call, ElevatorSnapshot
from ..motion import MotionModel

_UNRESOLVED_MS = 3_600_000  # added to the clock for a call the replay could not finish


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


class CarReplay:
    def __init__(self, cfg: SimulationConfig) -> None:
        self._cfg = cfg
        self._motion = MotionModel(cfg)

    def arrivals(self, e: ElevatorSnapshot, now_ms: int, extra: Call | None = None) -> dict[int, int]:
        """Arrival time (ms) at the destination of every rider, queued call and the extra call."""
        cfg, motion, cap = self._cfg, self._motion, e.capacity
        riders = list(e.riders)
        waiting = list(e.queue) + ([extra] if extra is not None else [])
        out: dict[int, int] = {}
        d = e.direction
        has_settle = e.settle_floor is not None
        f = e.settle_floor if has_settle else round(e.position)
        t = now_ms + (e.settle_in_ms if has_settle else 0)

        def stop_direction() -> int:
            nonlocal d
            if not riders:
                mine = sorted((c for c in waiting if c.src == f), key=lambda c: (c.time_ms, c.id))
                if mine:
                    d = _sign(mine[0].dst - mine[0].src)
            return d

        def boardable() -> list[Call]:
            slots = cap - sum(1 for r in riders if r.dst != f)
            sd = stop_direction()
            if slots <= 0 or sd == 0:
                return []
            return [c for c in waiting if c.src == f and _sign(c.dst - c.src) == sd][:slots]

        def finish_stop(at: int) -> int:
            """Doors finished opening at `at`: riders get out, boarders get on, dwell, then close."""
            nonlocal riders, waiting
            leaving = [r for r in riders if r.dst == f]
            for r in leaving:
                out[r.id] = at
            riders = [r for r in riders if r.dst != f]
            boarders = boardable()
            boarded = {c.id for c in boarders}
            waiting = [c for c in waiting if c.id not in boarded]
            riders += boarders
            moved = len(leaving) + len(boarders)
            return at + (motion.dwell_ms(moved) if moved > 0 else 0) + cfg.close_ms

        if e.opening_in_ms is not None and has_settle:
            t = finish_stop(now_ms + e.opening_in_ms)
        elif extra is not None and e.trip_from_floor is not None and has_settle:
            # The engine shortens a trip to take a new pickup the car can still brake for.
            start, target, s = e.trip_from_floor, e.settle_floor, extra.src
            trip_d = _sign(target - start)
            if (
                len(riders) < cap
                and not (riders and _sign(extra.dst - extra.src) != trip_d)
                and (s - start) * trip_d > 0 and (target - s) * trip_d > 0
                and e.trip_elapsed_ms <= motion.brake_onset_ms(abs(s - start))
            ):
                f = s
                t = now_ms - e.trip_elapsed_ms + motion.travel_ms(abs(s - start))
            elif e.parking and s != target:  # a lobby call needs no stop on the way
                # A parking car stops at the first floor it can still brake for, then turns to the call.
                stop = motion.first_brakable_stop(start, target, e.trip_elapsed_ms)
                if stop is not None:
                    f = stop
                    t = now_ms - e.trip_elapsed_ms + motion.travel_ms(abs(stop - start))

        limit = 20 * (len(riders) + len(waiting) + 2)
        for _ in range(limit):
            if not (riders or waiting):
                break
            sd = stop_direction()
            if any(r.dst == f for r in riders) or boardable():
                t = finish_stop(t + cfg.open_ms)
                continue
            targets = {r.dst for r in riders}
            if len(riders) < cap:
                targets |= {c.src for c in waiting}
            targets.discard(f)
            if not targets:
                break
            ahead = [x for x in targets if (x - f) * sd > 0]
            if ahead:
                target = min(ahead, key=lambda x: abs(x - f))
            else:
                target = min(targets, key=lambda x: (abs(x - f), x))
                d = _sign(target - f)
            t += motion.travel_ms(abs(target - f))
            f = target
        for c in riders + waiting:
            out[c.id] = t + _UNRESOLVED_MS
        return out
