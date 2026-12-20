"""SQL guard: text in, one read-only query with a row limit out, or a rejection.

Also the pure rewrites of SQL text for a date range (only this module imports sqlglot).
"""

from bibuilder.modules.sqlguard._daterange import (
    DateRangeResult,
    TableRef,
    add_date_range,
    tables_read,
)
from bibuilder.modules.sqlguard._guard import GuardedQuery, guard

__all__ = [
    "DateRangeResult",
    "GuardedQuery",
    "TableRef",
    "add_date_range",
    "guard",
    "tables_read",
]
