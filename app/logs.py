"""JSON logging for DeployPulse.

Every log line is one JSON object, for example:
{"ts": "...", "level": "error", "event": "site check failed", "site": "demo", ...}
One line = one event, so Loki can read the fields and Grafana can filter by level.
"""
import json
import logging
import os
import sys
from datetime import datetime, timezone

OWNER = os.getenv("OWNER", "Ziyad Hezzam 20222022773")

# Python calls WARNING "warning"; we write the short names info / warn / error.
LEVEL_NAMES = {"DEBUG": "debug", "INFO": "info", "WARNING": "warn", "ERROR": "error", "CRITICAL": "error"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "level": LEVEL_NAMES.get(record.levelname, record.levelname.lower()),
            "app": "deploypulse",
            "owner": OWNER,
            "event": record.getMessage(),
        }
        # Extra fields passed with log.info("...", extra={"fields": {...}})
        line.update(getattr(record, "fields", {}))
        return json.dumps(line)


def get_logger() -> logging.Logger:
    log = logging.getLogger("deploypulse")
    if not log.handlers:                      # set up only once
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False
    return log
