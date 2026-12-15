from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Adding a type: one value here, one fit rule (here and in the web) and one web builder.
ChartType = Literal["bar", "line", "area", "pie", "scatter", "kpi"]

_Column = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ChartSpec(BaseModel):
    """Column names only, never colors or chart library options, so it reruns on new rows."""

    model_config = ConfigDict(extra="forbid")

    type: ChartType
    x: _Column | None
    """Category, time or numeric axis. Null for a KPI."""
    y: Annotated[list[_Column], Field(min_length=1, max_length=10)]
    """Numeric columns to draw."""
    series: _Column | None
    """Column whose values split one y into several lines or bars."""
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


# What the model must return. Strict structured output needs every field required.
SPEC_JSON_SCHEMA: dict[str, Any] = {
    "type": ["object", "null"],
    "properties": {
        "type": {"type": "string", "enum": list(get_args(ChartType))},
        "x": {"type": ["string", "null"]},
        "y": {"type": "array", "items": {"type": "string"}},
        "series": {"type": ["string", "null"]},
        "title": {"type": "string"},
    },
    "required": ["type", "x", "y", "series", "title"],
    "additionalProperties": False,
}
