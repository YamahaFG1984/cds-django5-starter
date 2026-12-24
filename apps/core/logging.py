"""Structured JSON logging and request-context log enrichment (ADR-009 / M9)."""

import datetime
import json
import logging

from apps.core.context import get_request_context


class RequestContextLogFilter(logging.Filter):
    """Attach request_id and client_ip from contextvars to every LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        ctx = get_request_context()
        record.request_id = ctx.request_id if ctx else "-"
        record.client_ip = ctx.client_ip if ctx and ctx.client_ip else "-"
        return True


class JSONLogFormatter(logging.Formatter):
    """Emit single-line JSON log entries suitable for Loki/ELK/CloudWatch."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.datetime.fromtimestamp(
                record.created,
                tz=datetime.UTC,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "client_ip": getattr(record, "client_ip", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)
