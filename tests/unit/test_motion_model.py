"""FR-04. Reference travel-time maths from docs/SRS.md section 6.1.

The reference function checks the design numbers now. The MotionModel tests
stay skipped until src/elevator_sim/engine.py provides it.
"""
import math

import pytest

FLOOR_M, V_MAX, ACC = 3.0, 2.0, 1.0


def reference_travel_ms(floors: int) -> int:
    d = floors * FLOOR_M
    d_ramp = V_MAX**2 / ACC  # accelerate plus brake
    if d <= d_ramp:
        t = 2 * math.sqrt(d / ACC)
    else:
        t = 2 * V_MAX / ACC + (d - d_ramp) / V_MAX
    return round(t * 1000)


@pytest.mark.parametrize("floors,expected", [(0, 0), (1, 3464), (2, 5000), (5, 9500)])
def test_reference_travel_matches_design_docs(floors, expected):
    assert reference_travel_ms(floors) == expected


@pytest.mark.skip(reason="stage 2: MotionModel not written")
@pytest.mark.parametrize("floors", [0, 1, 2, 5, 15])
def test_motion_model_matches_reference(floors):
    from elevator_sim.motion import MotionModel  # noqa: F401
    raise NotImplementedError


@pytest.mark.skip(reason="stage 2: MotionModel not written")
def test_stop_ms_uses_max_of_dwell_and_transfers():
    """stop_ms = open + max(min_dwell, transfers * transfer_per_passenger) + close."""
