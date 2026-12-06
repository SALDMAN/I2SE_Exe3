"""Floor and pixel geometry for the GUI (no pygame)."""
from __future__ import annotations


def floor_row_top(floor: int, floors: int, area_height: int) -> int:
    """Top pixel of a floor's row. Floor 0 is at the bottom."""
    return (floors - 1 - floor) * (area_height // floors)


def y_to_floor(y: int, floors: int, area_height: int) -> int | None:
    row = area_height // floors
    if y < 0 or y >= row * floors:
        return None
    return floors - 1 - y // row
