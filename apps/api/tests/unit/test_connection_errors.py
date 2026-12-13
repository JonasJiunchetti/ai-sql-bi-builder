import psycopg
import pytest
from pydantic import SecretStr

from bibuilder.modules.connections._schemas import ConnectionDetails
from bibuilder.modules.connections._target import connect_error


def _details(host: str = "db.example.com") -> ConnectionDetails:
    return ConnectionDetails(
        host=host, database="sales", username="reader", password=SecretStr("pw")
    )


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ('FATAL:  password authentication failed for user "reader"', "wrong_credentials"),
        ("fe_sendauth: no password supplied", "wrong_credentials"),
        ('FATAL:  database "sales" does not exist', "unknown_database"),
        ("[Errno -2] Name or service not known", "unknown_host"),
        ("connection to server failed: Connection refused", "unreachable"),
        ("server does not support SSL, but SSL was required", "tls_unsupported"),
        ("FATAL:  no pg_hba.conf entry for host", "not_allowed"),
        ("FATAL:  sorry, too many clients already", "too_many_connections"),
        ("something new", "connection_failed"),
    ],
)
def test_driver_errors_become_known_messages(raw: str, code: str) -> None:
    error = connect_error(_details(), psycopg.OperationalError(raw))

    assert error.code == code
    assert raw not in error.message


def test_timeout_is_reported() -> None:
    assert connect_error(_details(), TimeoutError()).code == "connection_timeout"


def test_localhost_is_explained() -> None:
    error = connect_error(_details("localhost"), psycopg.OperationalError("Connection refused"))

    assert "not your computer" in error.message
