"""Where a new chart goes on the 12-column grid (foundations Part B, "Dashboard grid")."""

from collections.abc import Sequence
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
