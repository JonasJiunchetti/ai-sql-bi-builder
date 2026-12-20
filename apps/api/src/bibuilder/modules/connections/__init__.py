"""User database connections: storage, schema introspection and read-only access."""

from bibuilder.modules.connections._introspection import read_schema
from bibuilder.modules.connections._query import run_query
from bibuilder.modules.connections._router import router
from bibuilder.modules.connections._schemas import ConnectionDetails, DatabaseSchema, QueryResult
from bibuilder.modules.connections._service import (
    PasswordUnreadableError,
    details_of,
    rotate_passwords,
)
from bibuilder.modules.connections._service import get as get_connection
from bibuilder.modules.connections._usage import ConnectionUser, register_usage

__all__ = [
    "ConnectionDetails",
    "ConnectionUser",
    "DatabaseSchema",
    "PasswordUnreadableError",
    "QueryResult",
    "details_of",
    "get_connection",
    "read_schema",
    "register_usage",
    "rotate_passwords",
    "router",
    "run_query",
]
