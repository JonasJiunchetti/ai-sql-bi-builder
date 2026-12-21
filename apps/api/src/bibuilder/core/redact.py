"""Masks secret values in every log record, from any logger (foundations Part B, "Runtime
settings", constraint 8).

`install()` wraps the log record factory once, so records are masked where they are made, before
any handler or formatter sees them. `set_secrets()` gives it the values to hide; the settings
module calls it after each rebuild.
"""

import logging
import threading
import traceback
from typing import Any

MASK = "********"
MIN_LENGTH = 6
"""Shorter values are not masked: hiding every "abc" in every log line would garble the logs."""

_secrets: tuple[str, ...] = ()
_lock = threading.Lock()
_installed = False


def set_secrets(values: list[str]) -> None:
    global _secrets
    # Longest first, so a secret that contains another is hidden whole.
    _secrets = tuple(sorted({v for v in values if len(v) >= MIN_LENGTH}, key=len, reverse=True))


def mask(text: str) -> str:
    for secret in _secrets:
        if secret in text:
            text = text.replace(secret, MASK)
    return text


def _masked(record: logging.LogRecord) -> logging.LogRecord:
    if not _secrets:
        return record
    try:
        message = record.getMessage()
    except Exception:  # a bad format string: logging reports it later, as usual
        return record
    hidden = mask(message)
    if hidden != message:
        record.msg, record.args = hidden, None
    if record.exc_info and record.exc_info[1] is not None and not record.exc_text:
        text = "".join(traceback.format_exception(*record.exc_info)).rstrip("\n")
        record.exc_text = mask(text)
    return record


def install() -> None:
    global _installed
    with _lock:
        if _installed:
            return
        make = logging.getLogRecordFactory()

        def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
            return _masked(make(*args, **kwargs))

        logging.setLogRecordFactory(factory)
        _installed = True
