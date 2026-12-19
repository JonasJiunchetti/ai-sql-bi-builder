"""Where a new chart goes (F006, FR-4), and the rules a saved layout follows (F007)."""

import pytest

from bibuilder.modules.dashboards._layout import (
    Box,
    LayoutError,
    Placement,
    check_layout,
    next_position,
)


def test_first_chart_takes_the_top_left_half() -> None:
    assert next_position([]) == Box(0, 0, 6, 4)


def test_charts_saved_one_after_another_fill_two_columns() -> None:
    boxes: list[Box] = []
    for _ in range(5):
        boxes.append(next_position(boxes))
    assert [(b.x, b.y) for b in boxes] == [(0, 0), (6, 0), (0, 4), (6, 4), (0, 8)]


def test_a_full_width_bottom_row_starts_a_new_row() -> None:
    assert next_position([Box(0, 0, 12, 8)]) == Box(0, 8, 6, 4)


def test_never_overlaps_a_tall_chart_on_the_right() -> None:
    placed = next_position([Box(0, 0, 6, 4), Box(6, 0, 6, 10)])
    assert placed == Box(0, 10, 6, 4) or not placed.overlaps(Box(6, 0, 6, 10))
    assert not placed.overlaps(Box(0, 0, 6, 4))


# F007: the rules a saved layout must follow.


def _tile(chart: int, x: int, y: int, w: int = 6, h: int = 4, kpi: bool = False) -> Placement:
    return Placement(chart, Box(x, y, w, h), kpi)


def test_a_valid_layout_passes() -> None:
    check_layout([_tile(1, 0, 0, 12), _tile(2, 0, 4), _tile(3, 6, 4)], {1, 2, 3})


@pytest.mark.parametrize(
    ("tiles", "message"),
    [
        ([_tile(1, 0, 0), _tile(2, 3, 2)], "Charts 1 and 2 overlap."),
        ([_tile(1, 0, 0)], "Chart 2 is missing from the layout."),
        ([_tile(1, 0, 0), _tile(2, 6, 0), _tile(9, 0, 4)], "Chart 9 is not on this dashboard."),
        ([_tile(1, 0, 0), _tile(1, 6, 0), _tile(2, 0, 4)], "Chart 1 appears more than once"),
        ([_tile(1, 8, 0), _tile(2, 0, 4)], "Chart 1 goes past the right edge"),
        ([_tile(1, -1, 0), _tile(2, 0, 4)], "Chart 1 has a negative position."),
        ([_tile(1, 0, 0, w=2), _tile(2, 0, 4)], "Chart 1 must be 3 to 12 columns wide."),
        ([_tile(1, 0, 0, h=1), _tile(2, 0, 4)], "Chart 1 must be 2 to 12 rows tall."),
        ([_tile(1, 0, 0, h=13), _tile(2, 0, 13)], "Chart 1 must be 2 to 12 rows tall."),
        ([_tile(1, 0, 0, w=13), _tile(2, 0, 4)], "Chart 1 must be 3 to 12 columns wide."),
        ([_tile(1, 0, 0), _tile(2, 0, 289)], "Chart 2 is placed too far down."),
    ],
)
def test_a_broken_layout_is_refused(tiles: list[Placement], message: str) -> None:
    with pytest.raises(LayoutError, match=message):
        check_layout(tiles, {1, 2})


def test_a_kpi_can_be_two_by_two_but_no_smaller() -> None:
    check_layout([_tile(1, 0, 0, w=2, h=2, kpi=True)], {1})
    with pytest.raises(LayoutError, match="must be 2 to 12 columns wide"):
        check_layout([_tile(1, 0, 0, w=1, h=2, kpi=True)], {1})


def test_an_empty_dashboard_has_an_empty_layout() -> None:
    check_layout([], set())
