"""Date range on saved SQL: which tables a query reads, and the range added to one of them.

Pure functions. The rewritten text is not checked here: callers pass it through `guard`.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from sqlglot import exp
from sqlglot.errors import SqlglotError

from bibuilder.modules.sqlguard._guard import _DIALECT, _parse, _rejected

_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_]*")


@dataclass(frozen=True, slots=True)
class TableRef:
    """A table a query reads, as Postgres would fold the names (unquoted names lowercased)."""

    schema: str | None
    """Null when the SQL did not qualify the table."""
    name: str


@dataclass(frozen=True, slots=True)
class DateRangeResult:
    sql: str
    """The SQL with the range added, or the SQL as given when it was not placed."""
    placed: bool


def _folded(identifier: exp.Expression | None) -> str | None:
    if not isinstance(identifier, exp.Identifier):
        return None
    return identifier.name if identifier.args.get("quoted") else identifier.name.lower()


def _cte_names(query: exp.Query) -> set[str]:
    return {name for cte in query.find_all(exp.CTE) if (name := cte.alias.lower())}


def _real_tables(query: exp.Query) -> list[tuple[exp.Table, TableRef]]:
    """Tables read from storage. CTE references and table functions are left out."""
    ctes = _cte_names(query)
    found: list[tuple[exp.Table, TableRef]] = []
    for node in query.find_all(exp.Table):
        name = _folded(node.this)
        if name is None:
            continue
        schema = _folded(node.args.get("db"))
        if schema is None and name in ctes:
            continue
        found.append((node, TableRef(schema, name)))
    return found


def tables_read(sql: str) -> list[TableRef]:
    """Every table the SQL reads, once each, sorted by schema then name.

    Raises ApiError when the SQL cannot be parsed or is not a SELECT."""
    try:
        query = _parse(sql)
        refs = [ref for _, ref in _real_tables(query)]
    except SqlglotError, RecursionError:
        raise _rejected("This SQL is too complex to check, so it was not run.") from None
    return sorted(set(refs), key=lambda ref: (ref.schema or "", ref.name))


def _column_part(name: str) -> exp.Identifier:
    return exp.to_identifier(name, quoted=_PLAIN_NAME.fullmatch(name) is None)


def _date(day: date) -> exp.Expression:
    # CAST('2026-01-31' AS DATE): the text is a validated date, never user-written SQL.
    return exp.Cast(this=exp.Literal.string(day.isoformat()), to=exp.DataType.build("date"))


def add_date_range(
    sql: str,
    *,
    schema: str,
    table: str,
    column: str,
    start: date | None,
    end: date | None,
) -> DateRangeResult:
    """Adds `column >= start AND column < end + 1 day` to the WHERE of the query level that reads
    the table. Both ends are whole dates and both are included; either may be None.

    Placed only when the table is read exactly once and not inside UNION, INTERSECT or EXCEPT.
    Otherwise the SQL comes back unchanged with `placed` false.
    """
    unchanged = DateRangeResult(sql, False)
    if start is None and end is None:
        return unchanged
    try:
        query = _parse(sql)
        wanted = TableRef(schema, table)
        matches = [
            node
            for node, ref in _real_tables(query)
            if ref.name == wanted.name and ref.schema in (None, wanted.schema)
        ]
        if len(matches) != 1:
            return unchanged
        node = matches[0]
        if node.find_ancestor(exp.SetOperation) is not None:
            return unchanged
        select = node.find_ancestor(exp.Select)
        if select is None:
            return unchanged

        alias = node.args.get("alias")
        qualifier = alias.this if isinstance(alias, exp.TableAlias) else node.this
        target = exp.Column(this=_column_part(column), table=qualifier.copy())

        conditions: list[exp.Expression] = []
        if start is not None:
            conditions.append(exp.GTE(this=target.copy(), expression=_date(start)))
        if end is not None and end < date.max:
            conditions.append(exp.LT(this=target.copy(), expression=_date(end + timedelta(days=1))))
        if not conditions:
            return unchanged
        for condition in conditions:
            select.where(condition, append=True, copy=False)
        return DateRangeResult(query.sql(dialect=_DIALECT, comments=False), True)
    except SqlglotError, RecursionError:
        raise _rejected("This SQL is too complex to check, so it was not run.") from None
