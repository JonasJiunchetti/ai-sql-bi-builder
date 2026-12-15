"""Checks a suggested chart against the result it is drawn from. The web applies the same fit
rules again when the user reruns the SQL (apps/web/src/shared/charts/fit.ts)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from pydantic import ValidationError

from bibuilder.modules.charts._spec import ChartSpec

PIE_MAX_SLICES = 12

NO_CHART_FITS = "No chart fits this result, so it is shown as a table."
SPEC_DOES_NOT_FIT = "The suggested chart does not match the result, so it is shown as a table."


class Column(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def kind(self) -> str: ...


Value = int | float | bool | str | None


@dataclass(frozen=True)
class ChartCheck:
    chart: ChartSpec | None
    note: str | None
    """Why there is no chart. Null when there is one."""


def check(raw: object, columns: Sequence[Column], rows: Sequence[Sequence[Value]]) -> ChartCheck:
    """Never raises: a chart that cannot be drawn leaves the table with a note."""
    if raw is None:
        return ChartCheck(None, NO_CHART_FITS)
    try:
        spec = ChartSpec.model_validate(raw)
    except ValidationError:
        return ChartCheck(None, SPEC_DOES_NOT_FIT)
    fitted = _fit(spec, columns, rows)
    if fitted is None:
        return ChartCheck(None, SPEC_DOES_NOT_FIT)
    return ChartCheck(fitted, None)


def _fit(
    spec: ChartSpec, columns: Sequence[Column], rows: Sequence[Sequence[Value]]
) -> ChartSpec | None:
    names = [column.name for column in columns]

    def index(name: str) -> int | None:
        # A name used twice is ambiguous, so it counts as missing.
        return names.index(name) if names.count(name) == 1 else None

    y = [index(name) for name in spec.y]
    if None in y or len(set(spec.y)) != len(spec.y):
        return None
    if any(columns[i].kind != "number" for i in y if i is not None):
        return None
    if spec.series is not None and (index(spec.series) is None or len(spec.y) != 1):
        return None

    if spec.type == "kpi":
        if len(spec.y) != 1 or spec.series is not None or len(rows) != 1:
            return None
        return spec.model_copy(update={"x": None})

    x = index(spec.x) if spec.x is not None else None
    if x is None:
        return None
    if spec.type == "scatter" and columns[x].kind != "number":
        return None
    if spec.type == "pie" and not _pie_fits(spec, y[0], rows):
        return spec.model_copy(update={"type": "bar"})
    return spec


def _pie_fits(spec: ChartSpec, y: int | None, rows: Sequence[Sequence[Value]]) -> bool:
    if len(spec.y) != 1 or spec.series is not None or y is None:
        return False
    return len(rows) <= PIE_MAX_SLICES and not any(_negative(row[y]) for row in rows)


def _negative(value: Value) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    try:
        return float(value) < 0
    except ValueError:
        return False
