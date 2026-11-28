import json
import logging
from datetime import UTC, datetime
from typing import Any

_configured_loggers: set[str] = set()


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    **fields: Any,
) -> None:
    record = {
        "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "level": logging.getLevelName(level).lower(),
        "event": event,
        **fields,
    }
    if logger.name not in _configured_loggers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        _configured_loggers.add(logger.name)
    logger.log(level, json.dumps(record, separators=(",", ":"), default=str))
