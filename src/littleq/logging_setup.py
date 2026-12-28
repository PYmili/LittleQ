import logging
import re
from typing import Any

TOKEN_PATTERN = re.compile(r"token=[^&\s\"']+")


class TokenRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = TOKEN_PATTERN.sub("token=***", message)
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


def build_log_config(level: str) -> dict[str, Any]:
    log_level = level.upper()
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "redact_token": {"()": "littleq.logging_setup.TokenRedactingFilter"},
        },
        "formatters": {
            "uvicorn": {"format": "%(levelname)s:     %(message)s"},
            "app": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        },
        "handlers": {
            "uvicorn": {
                "class": "logging.StreamHandler",
                "formatter": "uvicorn",
                "filters": ["redact_token"],
            },
            "app": {
                "class": "logging.StreamHandler",
                "formatter": "app",
                "filters": ["redact_token"],
            },
        },
        "loggers": {
            "uvicorn": {"handlers": ["uvicorn"], "level": log_level, "propagate": False},
            "uvicorn.error": {"level": log_level},
            "uvicorn.access": {"level": log_level, "propagate": False},
            "littleq": {"handlers": ["app"], "level": log_level, "propagate": False},
        },
        "root": {"handlers": ["app"], "level": log_level},
    }
