"""The chart spec against the result it is drawn from: every rule of F005."""

from typing import Any

import pytest

from bibuilder.modules.charts import NO_CHART_FITS, SPEC_DOES_NOT_FIT, check
from bibuilder.modules.connections import QueryResult

BY_TYPE = QueryResult.model_validate(
    {
        "columns": [
            {"name": "product_type", "kind": "text"},
            {"name": "revenue", "kind": "number"},
            {"name": "orders", "kind": "number"},
        ],
        "rows": [["A", "10.50", 3], ["B", "20", 4], ["C", None, 1]],
        "truncated": False,
        "sql": "select …",
    }
)


def spec(**changes: Any) -> dict[str, Any]:
    return {
        "type": "bar",
        "x": "product_type",
        "y": ["revenue"],
        "series": None,
        "title": "Revenue by product type",
    } | changes


def run(raw: object, result: QueryResult = BY_TYPE) -> tuple[dict[str, Any] | None, str | None]:
    outcome = check(raw, result.columns, result.rows)
    return (outcome.chart.model_dump() if outcome.chart else None), outcome.note


def result(columns: list[tuple[str, str]], rows: list[list[Any]]) -> QueryResult:
    return QueryResult.model_validate(
        {
            "columns": [{"name": n, "kind": k} for n, k in columns],
            "rows": rows,
            "truncated": False,
            "sql": "",
        }
    )


@pytest.mark.parametrize("chart_type", ["bar", "line", "area", "pie"])
def test_a_fitting_spec_is_kept(chart_type: str) -> None:
    assert run(spec(type=chart_type)) == (spec(type=chart_type), None)


def test_several_numeric_y() -> None:
    assert run(spec(y=["revenue", "orders"]))[0] == spec(y=["revenue", "orders"])


def test_no_suggestion_leaves_the_table_with_a_note() -> None:
    assert run(None) == (None, NO_CHART_FITS)


@pytest.mark.parametrize(
    "raw",
    [
        "bar",
        [],
        spec(type="radar"),
        spec(y=[]),
        spec(title=" "),
        spec(colors=["red"]),  # never chart library options
        {k: v for k, v in spec().items() if k != "series"},
    ],
)
def test_a_malformed_spec_leaves_the_table_with_a_note(raw: object) -> None:
    assert run(raw) == (None, SPEC_DOES_NOT_FIT)


@pytest.mark.parametrize(
    "raw",
    [
        spec(x="missing"),
        spec(y=["missing"]),
        spec(series="missing"),
        spec(y=["product_type"]),  # not numeric
        spec(y=["revenue", "revenue"]),
        spec(x=None),  # only a KPI has no x
        spec(type="scatter"),  # scatter needs a numeric x
        spec(series="product_type", y=["revenue", "orders"]),  # series splits a single y
    ],
)
def test_columns_must_exist_and_fit(raw: object) -> None:
    assert run(raw) == (None, SPEC_DOES_NOT_FIT)


def test_a_duplicated_column_name_is_ambiguous() -> None:
    twice = result([("k", "text"), ("v", "number"), ("v", "number")], [["a", 1, 2]])
    assert run(spec(x="k", y=["v"]), twice) == (None, SPEC_DOES_NOT_FIT)


def test_scatter_with_a_numeric_x() -> None:
    assert run(spec(type="scatter", x="orders"))[0] == spec(type="scatter", x="orders")


def test_series() -> None:
    long = result(
        [("month", "date"), ("region", "text"), ("revenue", "number")],
        [["2026-01-01", "N", 1], ["2026-01-01", "S", 2]],
    )
    raw = spec(type="line", x="month", series="region")
    assert run(raw, long)[0] == raw


class TestKpi:
    total = result([("total_revenue", "number")], [["1234.5"]])

    def test_one_row_and_one_y(self) -> None:
        raw = spec(type="kpi", x=None, y=["total_revenue"])
        assert run(raw, self.total) == (raw, None)

    def test_x_is_ignored(self) -> None:
        raw = spec(type="kpi", x="total_revenue", y=["total_revenue"])
        assert run(raw, self.total)[0] == raw | {"x": None}

    @pytest.mark.parametrize(
        "raw",
        [
            spec(type="kpi", x=None, y=["revenue"]),  # three rows
            spec(type="kpi", x=None, y=["revenue", "orders"]),
            spec(type="kpi", x=None, y=["revenue"], series="product_type"),
        ],
    )
    def test_otherwise_no_chart(self, raw: object) -> None:
        assert run(raw) == (None, SPEC_DOES_NOT_FIT)

    def test_no_rows(self) -> None:
        empty = result([("total_revenue", "number")], [])
        assert run(spec(type="kpi", x=None, y=["total_revenue"]), empty)[1] == SPEC_DOES_NOT_FIT


class TestPieShownAsBar:
    def test_two_y(self) -> None:
        raw = spec(type="pie", y=["revenue", "orders"])
        assert run(raw)[0] == raw | {"type": "bar"}

    def test_series(self) -> None:
        long = result([("k", "text"), ("s", "text"), ("v", "number")], [["a", "b", 1]])
        raw = spec(type="pie", x="k", y=["v"], series="s")
        assert run(raw, long)[0] == raw | {"type": "bar"}

    def test_negative_values(self) -> None:
        signed = result([("k", "text"), ("v", "number")], [["a", 5], ["b", "-0.5"]])
        raw = spec(type="pie", x="k", y=["v"])
        assert run(raw, signed)[0] == raw | {"type": "bar"}

    def test_more_than_twelve_slices(self) -> None:
        rows: list[list[Any]] = [[str(i), i] for i in range(12)]
        raw = spec(type="pie", x="k", y=["v"])
        assert run(raw, result([("k", "text"), ("v", "number")], rows))[0] == raw
        rows.append(["12", 12])
        assert run(raw, result([("k", "text"), ("v", "number")], rows))[0] == raw | {"type": "bar"}
