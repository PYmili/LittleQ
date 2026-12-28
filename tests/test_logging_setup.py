import logging

from littleq.logging_setup import TokenRedactingFilter


def _make_record(message: str, *args: object) -> logging.LogRecord:
    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=args,
        exc_info=None,
    )
    TokenRedactingFilter().filter(record)
    return record


def test_redacts_token_query_parameter():
    record = _make_record("WebSocket /ws?token=secret-token [accepted]")
    assert record.getMessage() == "WebSocket /ws?token=*** [accepted]"


def test_redacts_token_in_formatted_args():
    record = _make_record("connected %s", "ws://127.0.0.1:8765/ws?token=abc123&x=1")
    assert record.getMessage() == "connected ws://127.0.0.1:8765/ws?token=***&x=1"


def test_keeps_message_without_token():
    record = _make_record("health check ok")
    assert record.getMessage() == "health check ok"
