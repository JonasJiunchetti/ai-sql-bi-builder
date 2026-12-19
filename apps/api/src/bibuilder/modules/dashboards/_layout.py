"""Where a new chart goes on the 12-column grid (foundations Part B, "Dashboard grid")."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass

COLUMNS = 12
DEFAULT_W = COLUMNS // 2
DEFAULT_H = 4


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int

    def overlaps(self, other: Box) -> bool:
        return (
            self.x < other.x + other.w
            and other.x < self.x + self.w
            and self.y < other.y + other.h
            and other.y < self.y + self.h
        )


def next_position(existing: Sequence[Box]) -> Box:
    """Half the width, at the bottom. The bottom row's free half is used before a new row starts,
    so charts saved one after another fill two columns."""
    bottom = max((box.y + box.h for box in existing), default=0)
    top = max(bottom - DEFAULT_H, 0)
    for x in (0, DEFAULT_W):
        candidate = Box(x, top, DEFAULT_W, DEFAULT_H)
        if not any(candidate.overlaps(box) for box in existing):
            return candidate
    return Box(0, bottom, DEFAULT_W, DEFAULT_H)


MIN_W = 3
MIN_W_KPI = 2
MIN_H = 2
MAX_W = COLUMNS
MAX_H = 12
MAX_Y = 24 * MAX_H
"""24 charts of the tallest size, one under the other."""


@dataclass(frozen=True)
class Placement:
    id: int
    box: Box
    kpi: bool
    """A KPI tile can be narrower than the others."""


class LayoutError(ValueError):
    """Why a layout cannot be saved, in words for the user."""


def check_layout(placements: Sequence[Placement], chart_ids: Collection[int]) -> None:
    """Every chart exactly once, each inside the grid and its size limits, and no overlaps."""
    seen: set[int] = set()
    for placement in placements:
        if placement.id in seen:
            raise LayoutError(f"Chart {placement.id} appears more than once in the layout.")
        seen.add(placement.id)
    if unknown := seen - set(chart_ids):
        raise LayoutError(f"Chart {min(unknown)} is not on this dashboard.")
    if missing := set(chart_ids) - seen:
        raise LayoutError(f"Chart {min(missing)} is missing from the layout.")
    for placement in placements:
        _check_box(placement)
    for index, placement in enumerate(placements):
        for other in placements[index + 1 :]:
            if placement.box.overlaps(other.box):
                raise LayoutError(f"Charts {placement.id} and {other.id} overlap.")


def _check_box(placement: Placement) -> None:
    box, chart = placement.box, placement.id
    min_w = MIN_W_KPI if placement.kpi else MIN_W
    if box.x < 0 or box.y < 0:
        raise LayoutError(f"Chart {chart} has a negative position.")
    if box.y > MAX_Y:
        raise LayoutError(f"Chart {chart} is placed too far down.")
    if not min_w <= box.w <= MAX_W:
        raise LayoutError(f"Chart {chart} must be {min_w} to {MAX_W} columns wide.")
    if not MIN_H <= box.h <= MAX_H:
        raise LayoutError(f"Chart {chart} must be {MIN_H} to {MAX_H} rows tall.")
    if box.x + box.w > COLUMNS:
        raise LayoutError(f"Chart {chart} goes past the right edge of the {COLUMNS}-column grid.")
