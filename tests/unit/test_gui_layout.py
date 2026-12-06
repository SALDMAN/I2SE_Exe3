from elevator_sim.gui_layout import floor_row_top, y_to_floor


def test_floor_row_top():
    assert floor_row_top(0, 16, 800) == 750
    assert floor_row_top(15, 16, 800) == 0


def test_y_to_floor():
    assert y_to_floor(760, 16, 800) == 0
    assert y_to_floor(10, 16, 800) == 15
    assert y_to_floor(-1, 16, 800) is None
    assert y_to_floor(800, 16, 800) is None


def test_round_trip_every_floor():
    for f in range(16):
        assert y_to_floor(floor_row_top(f, 16, 800) + 1, 16, 800) == f
