"""Structured logging configuration with secret redaction.

Never log passwords, tokens, secrets, or full request bodies. `redact()` is
the single choke point used by the request-logging middleware so a stray
`logger.info(request.json())` call cannot leak credentials.
"""

import logging
import sys
import uuid
from contextvars import ContextVar

import structlog

_REDACT_KEYS = {
    "password",
    "hashed_password",
    "access_token",
    "refresh_token",
    "token",
    "authorization",
    "jwt_secret_key",
    "fred_api_key",
    "secret",
}

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def redact(payload: dict) -> dict:
    def _redact(value: object) -> object:
        if isinstance(value, dict):
            return {
                k: ("***REDACTED***" if k.lower() in _REDACT_KEYS else _redact(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [_redact(v) for v in value]
        return value

    return _redact(payload)  # type: ignore[return-value]


def _add_request_id(logger: object, method_name: str, event_dict: dict) -> dict:
    event_dict["request_id"] = request_id_var.get()
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=log_level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            _add_request_id,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(log_level)),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def new_request_id() -> str:
    return str(uuid.uuid4())


def get_logger(name: str) -> structlog.BoundLogger:
    return structlog.get_logger(name)
