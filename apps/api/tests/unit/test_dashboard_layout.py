"""Where a new chart goes (F006, FR-4)."""

from bibuilder.modules.dashboards._layout import Box, next_position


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
