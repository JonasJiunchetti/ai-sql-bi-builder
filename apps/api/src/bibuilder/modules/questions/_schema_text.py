"""Compact text form of a schema for the prompt: names, types, keys and comments. Never values."""

import re

from fastapi import status

from bibuilder.core.errors import ApiError
from bibuilder.modules.connections import DatabaseSchema

# Groq's free tier allows 8K tokens per minute, shared by the instructions, the question, this text
# and the answer. Bytes, because text in other alphabets takes more tokens per character.
MAX_SCHEMA_BYTES = 12_000

_SCHEMA_TAG = re.compile(r"</?\s*(schema|question)\s*>", re.IGNORECASE)
_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_]*")


def _identifier(name: str) -> str:
    return name if _PLAIN_NAME.fullmatch(name) else '"' + _one_line(name).replace('"', '""') + '"'


def _one_line(text: str) -> str:
    # A line break or our own tag in a comment must not look like the end of the schema.
    return _SCHEMA_TAG.sub("", " ".join(text.split()))


def schema_text(schema: DatabaseSchema) -> str:
    if not schema.tables:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "no_tables",
            "This database user cannot read any tables, so there is nothing to ask about.",
        )
    lines: list[str] = []
    for table in schema.tables:
        comment = f" -- {_one_line(table.comment)}" if table.comment else ""
        name = f"{_identifier(table.schema_name)}.{_identifier(table.name)}"
        lines.append(f"{table.kind} {name}{comment}")
        for column in table.columns:
            parts = [f"  {_identifier(column.name)} {_one_line(column.type)}"]
            if column.primary_key:
                parts.append("primary key")
            if column.references:
                parts.append(f"references {_one_line(column.references)}")
            if column.comment:
                parts.append(f"-- {_one_line(column.comment)}")
            lines.append(" ".join(parts))
    text = "\n".join(lines)
    if len(text.encode()) > MAX_SCHEMA_BYTES:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "schema_too_large",
            f"This database is too large to ask about: {len(schema.tables)} tables do not fit in "
            "one request. Connect with a database user that can read only the tables you need.",
        )
    return text
