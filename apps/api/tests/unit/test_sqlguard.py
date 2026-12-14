import logging

import pytest

from bibuilder.core.errors import ApiError
from bibuilder.modules.sqlguard import guard


def _sql(sql: str, row_cap: int = 1000) -> str:
    return " ".join(guard(sql, row_cap=row_cap).sql.split())


@pytest.mark.parametrize(
    "sql",
    [
        "select 1",
        "SELECT 1;",
        "select 1; -- done",
        "  sElEcT /* hi */ 1 -- bye",
        "with a as (select 1 as x), b as (select * from a) select * from b",
        "with recursive n(i) as (select 1 union all select i + 1 from n) select * from n",
        "select 1 union all select 2 except select 3",
        "(select 1)",
        "select sum(x) over (partition by y order by z) from t",
        "select percentile_cont(0.5) within group (order by a) from t",
        "select count(*) filter (where a like '%x%') from t where b % 2 = 0",
        "select date_trunc('month', d)::date, j ->> 'a' from t",
        'select "Delete", "update" from "Drop"',
        "select 'drop table x; delete from y' as note",
        "select pg_size_pretty(pg_total_relation_size('t'))",
    ],
)
def test_accepts_reads(sql: str) -> None:
    assert _sql(sql).endswith("LIMIT 1001")


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("", "no SQL"),
        (" ; -- nothing", "no SQL"),
        ("select 1; select 2", "one statement"),
        ("select 1; drop table t", "one statement"),
        ("insert into t values (1)", "Only SELECT"),
        ("update t set a = 1", "Only SELECT"),
        ("delete from t", "Only SELECT"),
        ("merge into t using s on t.a = s.a when matched then delete", "Only SELECT"),
        ("DrOp TaBlE t", "Only SELECT"),
        ("/* select */ truncate t", "Only SELECT"),
        ("create table a as select 1", "Only SELECT"),
        ("alter table t add column a int", "Only SELECT"),
        ("grant select on t to public", "Only SELECT"),
        ("copy t to stdout", "Only SELECT"),
        ("copy (select 1) to program 'id'", "Only SELECT"),
        ("set role postgres", "Only SELECT"),
        ("set transaction read write", "Only SELECT"),
        ("reset all", "Only SELECT"),
        ("begin", "Only SELECT"),
        ("commit", "Only SELECT"),
        ("do $$ begin end $$", "Only SELECT"),
        ("call f()", "Only SELECT"),
        ("explain analyze select 1", "Only SELECT"),
        ("vacuum", "Only SELECT"),
        ("with a as (delete from t returning *) select * from a", "insert, update or delete"),
        ("with a as (insert into t values (1) returning *) select 1", "insert, update or delete"),
        (
            "select * from (with a as (update t set x = 1 returning *) select * from a) q",
            "insert, update or delete",
        ),
        ("select * into copy_of_t from t", "SELECT INTO"),
        ("select * from t for update", "Locking rows"),
        ("select * from (select * from t for share) q", "Locking rows"),
        ("select * from t where a = $1", "Parameters"),
        ("select * from t where a = :name", "Parameters"),
        ("select 1 from", "could not be understood"),
        ("what is the revenue?", "."),
        ("select * from t fetch first 5 rows with ties", "FETCH"),
    ],
)
def test_rejects_everything_else(sql: str, reason: str) -> None:
    with pytest.raises(ApiError) as error:
        guard(sql, row_cap=1000)
    assert error.value.status_code == 422
    assert error.value.code == "sql_rejected"
    assert reason in error.value.message


@pytest.mark.parametrize(
    "call",
    [
        "pg_sleep(10)",
        "PG_SLEEP (10)",
        "pg_catalog.pg_sleep(10)",
        '"pg_sleep"(10)',
        'pg_catalog."pg_sleep" /* x */ (10)',
        'U&"\\0070g_sleep"(10)',
        "pg_sleep_for('5 minutes')",
        "set_config('transaction_read_only', 'off', true)",
        "nextval('s')",
        "pg_terminate_backend(1)",
        "pg_cancel_backend(1)",
        "pg_advisory_lock(1)",
        "pg_try_advisory_xact_lock(1)",
        "pg_read_file('/etc/passwd')",
        "pg_read_binary_file('/etc/passwd')",
        "pg_ls_dir('.')",
        "lo_import('/etc/passwd')",
        "query_to_xml('delete from t', true, true, '')",
        "query_to_xml_and_xmlschema('select 1', true, true, '')",
        "table_to_xml('t', true, true, '')",
        "dblink('host=x', 'select 1')",
        "dblink_exec('host=x', 'drop table t')",
        "aws_lambda.invoke('arn', '{}')",
        "pg_reload_conf()",
        "coalesce(1, length(pg_read_file('x')))",
    ],
)
def test_rejects_denied_functions(call: str) -> None:
    for sql in (f"select {call}", f"with a as (select 1 where {call} is null) select * from a"):
        with pytest.raises(ApiError, match="not allowed"):
            guard(sql, row_cap=1000)
    if not call.startswith("coalesce"):
        with pytest.raises(ApiError, match="not allowed"):
            guard(f"select * from {call} as f", row_cap=1000)


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        ("", "LIMIT 11"),
        ("limit 3", "LIMIT 3"),
        ("limit 10", "LIMIT 10"),
        ("limit 11", "LIMIT 11"),
        ("limit 500000", "LIMIT 11"),
        ("limit all", "LIMIT 11"),
        ("limit null", "LIMIT 11"),
        ("limit 5 + 500", "LIMIT LEAST(5 + 500, 11)"),
        ("limit 3 offset 7", "LIMIT 3 OFFSET 7"),
        ("offset 7", "LIMIT 11 OFFSET 7"),
        ("fetch first 5 rows only", "LIMIT 5"),
        ("fetch first 500 rows only", "LIMIT 11"),
        ("fetch first row only", "LIMIT 1"),
        ("union select 2 limit 500", "LIMIT 11"),
    ],
)
def test_limits_rows(tail: str, expected: str) -> None:
    assert _sql(f"select a from t {tail}", row_cap=10).endswith(expected)


def test_limit_inside_a_subquery_is_kept() -> None:
    sql = _sql("select * from (select a from t limit 5000) q", row_cap=10)
    assert "LIMIT 5000" in sql
    assert sql.endswith("LIMIT 11")


def test_very_deep_sql_is_rejected_not_a_crash() -> None:
    with pytest.raises(ApiError):
        guard("select " + "(" * 5000 + "1" + ")" * 5000, row_cap=10)


def test_sql_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ApiError):
        guard("do $$ begin raise notice 'confidential'; end $$", row_cap=10)
    assert "confidential" not in caplog.text
