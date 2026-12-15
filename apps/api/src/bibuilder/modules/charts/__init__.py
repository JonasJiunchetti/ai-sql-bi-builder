"""Chart spec: the fixed shape the model suggests, and its check against a query result."""

from bibuilder.modules.charts._spec import SPEC_JSON_SCHEMA, ChartSpec, ChartType
from bibuilder.modules.charts._validate import NO_CHART_FITS, SPEC_DOES_NOT_FIT, ChartCheck, check

__all__ = [
    "NO_CHART_FITS",
    "SPEC_DOES_NOT_FIT",
    "SPEC_JSON_SCHEMA",
    "ChartCheck",
    "ChartSpec",
    "ChartType",
    "check",
]
