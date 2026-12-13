"""User database connections: storage, schema introspection and read-only access."""

from bibuilder.modules.connections._introspection import read_schema
from bibuilder.modules.connections._query import run_query
from bibuilder.modules.connections._router import router
from bibuilder.modules.connections._schemas import DatabaseSchema, QueryResult
from bibuilder.modules.connections._service import details_of
from bibuilder.modules.connections._service import get as get_connection

__all__ = [
    "DatabaseSchema",
    "QueryResult",
    "details_of",
    "get_connection",
    "read_schema",
    "router",
    "run_query",
]
