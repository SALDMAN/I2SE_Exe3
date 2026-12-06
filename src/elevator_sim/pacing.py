"""Real-time pacing: turns wall-clock time into a number of engine steps."""
from __future__ import annotations


class Pacer:
    def __init__(self, step_ms: int = 50, speed: float = 1.0, max_steps_per_frame: int = 200) -> None:
        self._step_ms = step_ms
        self._max = max_steps_per_frame
        self._acc_ms = 0.0
        self._paused = False
        self._speed = 1.0
        self.set_speed(speed)

    def set_speed(self, speed: float) -> None:
        if speed <= 0:
            raise ValueError(f"speed must be positive, got {speed}")
        self._speed = speed

    def set_paused(self, paused: bool) -> None:
        self._paused = paused

    def advance(self, wall_dt_s: float) -> int:
        """Engine steps to run this frame. Excess beyond the cap is dropped."""
        if self._paused or wall_dt_s <= 0:
            return 0
        self._acc_ms += wall_dt_s * self._speed * 1000
        steps = int((self._acc_ms + 1e-6) // self._step_ms)
        if steps > self._max:
            self._acc_ms = 0.0
            return self._max
        self._acc_ms -= steps * self._step_ms
        return steps
