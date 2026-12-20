from datetime import date

import pytest

from bibuilder.core.errors import ApiError
from bibuilder.modules.sqlguard import TableRef, add_date_range, guard, tables_read

JAN = date(2026, 1, 1)
JAN_END = date(2026, 1, 31)
GE = "o.d >= CAST('2026-01-01' AS DATE)"
LT = "o.d < CAST('2026-02-01' AS DATE)"


def _place(sql: str, start: date | None = JAN, end: date | None = JAN_END, table: str = "orders"):  # type: ignore[no-untyped-def]
    result = add_date_range(sql, schema="public", table=table, column="d", start=start, end=end)
    return result.placed, " ".join(result.sql.split())


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        (
            "select sum(total) from orders",
            "SELECT SUM(total) FROM orders WHERE orders.d >= CAST('2026-01-01' AS DATE) "
            "AND orders.d < CAST('2026-02-01' AS DATE)",
        ),
        (
            "select sum(total) from orders o",
            f"SELECT SUM(total) FROM orders AS o WHERE {GE} AND {LT}",
        ),
        (
            "select sum(total) from public.orders as o",
            f"SELECT SUM(total) FROM public.orders AS o WHERE {GE} AND {LT}",
        ),
        (
            "select c.name from customers c join orders o on o.customer_id = c.id",
            f"SELECT c.name FROM customers AS c JOIN orders AS o ON o.customer_id = c.id "
            f"WHERE {GE} AND {LT}",
        ),
        (
            "with t as (select * from orders o) select count(*) from t",
            f"WITH t AS (SELECT * FROM orders AS o WHERE {GE} AND {LT}) SELECT COUNT(*) FROM t",
        ),
        (
            "select * from customers where id in (select customer_id from orders o)",
            f"SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders AS o "
            f"WHERE {GE} AND {LT})",
        ),
        (
            "select * from orders o where o.total > 5",
            f"SELECT * FROM orders AS o WHERE (o.total > 5 AND {GE}) AND {LT}",
        ),
        (
            "select * from orders o where o.a = 1 or o.b = 2",
            f"SELECT * FROM orders AS o WHERE ((o.a = 1 OR o.b = 2) AND {GE}) AND {LT}",
        ),
        (
            "select customer_id, sum(total) s from orders o group by 1 having sum(total) > 3",
            f"SELECT customer_id, SUM(total) AS s FROM orders AS o WHERE {GE} AND {LT} "
            "GROUP BY 1 HAVING SUM(total) > 3",
        ),
    ],
)
def test_places_the_range_on_the_level_that_reads_the_table(sql: str, expected: str) -> None:
    placed, text = _place(sql)
    assert placed
    assert text == expected
    guard(text, row_cap=10)


@pytest.mark.parametrize(
    "sql",
    [
        "select 1",
        "select * from customers",
        "select * from orders a join orders b on a.id = b.id",
        "select id from orders union all select id from orders",
        "select id from customers union select customer_id from orders",
        "select id from orders intersect select id from customers",
        "with u as (select id from orders union all select id from customers) select * from u",
        "select * from other.orders",
        "select * from generate_series(1, 3)",
        "with orders as (select 1 as d) select * from orders",
        'select * from "Orders" o',
    ],
)
def test_not_placed_when_the_table_is_not_read_exactly_once_outside_a_set_operation(
    sql: str,
) -> None:
    result = add_date_range(
        sql, schema="public", table="orders", column="d", start=JAN, end=JAN_END
    )
    assert not result.placed
    assert result.sql == sql


def test_open_ended_ranges() -> None:
    assert _place("select * from orders o", end=None) == (
        True,
        f"SELECT * FROM orders AS o WHERE {GE}",
    )
    assert _place("select * from orders o", start=None) == (
        True,
        f"SELECT * FROM orders AS o WHERE {LT}",
    )
    assert _place("select * from orders o", start=None, end=None)[0] is False


def test_the_end_date_is_included_even_across_a_year_and_a_leap_day() -> None:
    _, text = _place("select * from orders o", start=None, end=date(2025, 12, 31))
    assert "o.d < CAST('2026-01-01' AS DATE)" in text
    _, text = _place("select * from orders o", start=None, end=date(2024, 2, 28))
    assert "CAST('2024-02-29' AS DATE)" in text


def test_the_last_representable_date_needs_no_upper_bound() -> None:
    assert _place("select * from orders o", start=None, end=date.max)[0] is False


def test_names_are_quoted_only_when_needed() -> None:
    result = add_date_range(
        'select * from "Orders"',
        schema="public",
        table="Orders",
        column="Order Date",
        start=JAN,
        end=None,
    )
    assert result.placed
    assert '"Orders"."Order Date" >= CAST(' in result.sql
    guard(result.sql, row_cap=10)


def test_a_malicious_looking_column_name_stays_one_identifier() -> None:
    result = add_date_range(
        "select * from orders",
        schema="public",
        table="orders",
        column='d" OR 1=1 --',
        start=JAN,
        end=None,
    )
    assert result.placed
    assert guard(result.sql, row_cap=10).sql.count("OR 1=1") == 1
    assert '"d"" OR 1=1 --"' in result.sql


def test_unparseable_sql_is_rejected() -> None:
    with pytest.raises(ApiError):
        add_date_range(
            "select from where", schema="public", table="t", column="d", start=JAN, end=None
        )
    with pytest.raises(ApiError):
        tables_read("drop table orders")


def test_tables_read() -> None:
    sql = (
        "with recent as (select * from public.orders) "
        "select * from recent r join Customers c on true "
        'join "Mixed" m on true join sales.items i on true join orders on true '
        "where exists (select 1 from orders)"
    )
    assert tables_read(sql) == [
        TableRef(None, "Mixed"),
        TableRef(None, "customers"),
        TableRef(None, "orders"),
        TableRef("public", "orders"),
        TableRef("sales", "items"),
    ]
    assert tables_read("select 1") == []
