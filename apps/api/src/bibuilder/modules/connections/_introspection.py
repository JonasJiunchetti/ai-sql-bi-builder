"""Reads tables, views, columns, comments and keys that the connected role can select."""

import psycopg
from fastapi import status

from bibuilder.core.errors import ApiError
from bibuilder.modules.connections._schemas import (
    ColumnInfo,
    ConnectionDetails,
    DatabaseSchema,
    TableInfo,
)
from bibuilder.modules.connections._target import open_read_only

INTROSPECTION_TIMEOUT_MS = 10_000

_COLUMNS_SQL = """
SELECT c.oid, n.nspname, c.relname, c.relkind IN ('v', 'm'), obj_description(c.oid, 'pg_class'),
       a.attnum, a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull,
       col_description(c.oid, a.attnum)
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f')
  AND NOT c.relispartition
  AND n.nspname <> 'information_schema'
  AND n.nspname !~ '^pg_'
  AND has_schema_privilege(n.oid, 'USAGE')
  AND has_column_privilege(c.oid, a.attnum, 'SELECT')
ORDER BY n.nspname, c.relname, a.attnum
"""

_KEYS_SQL = """
SELECT contype = 'p', conrelid, conkey, confrelid, confkey
FROM pg_catalog.pg_constraint
WHERE contype IN ('p', 'f') AND conrelid = ANY(%s)
"""


async def read_schema(details: ConnectionDetails) -> DatabaseSchema:
    async with open_read_only(details, statement_timeout_ms=INTROSPECTION_TIMEOUT_MS) as conn:
        try:
            columns = await (await conn.execute(_COLUMNS_SQL)).fetchall()
            oids = list({row[0] for row in columns})
            keys = await (await conn.execute(_KEYS_SQL, (oids,))).fetchall()
        except psycopg.Error:
            raise ApiError(
                status.HTTP_502_BAD_GATEWAY,
                "schema_unreadable",
                "Connected, but the list of tables could not be read. Try again.",
            ) from None

    labels = {(r[0], r[5]): f"{r[1]}.{r[2]}.{r[6]}" for r in columns}
    primary: set[tuple[int, int]] = set()
    references: dict[tuple[int, int], str] = {}
    for is_primary, table, own, target_table, target in keys:
        if is_primary:
            primary.update((table, attnum) for attnum in own)
        # A target the role cannot read is left out of the labels, so it is not shown.
        elif len(own) == 1 and (label := labels.get((target_table, target[0]))):
            references[(table, own[0])] = label

    tables: dict[int, TableInfo] = {}
    for oid, schema, name, is_view, comment, attnum, column, type_, nullable, note in columns:
        table = tables.setdefault(
            oid,
            TableInfo(
                schema_name=schema,
                name=name,
                kind="view" if is_view else "table",
                comment=comment,
                columns=[],
            ),
        )
        table.columns.append(
            ColumnInfo(
                name=column,
                type=type_,
                nullable=nullable,
                comment=note,
                primary_key=(oid, attnum) in primary,
                references=references.get((oid, attnum)),
            )
        )
    return DatabaseSchema(tables=list(tables.values()))
