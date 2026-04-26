"""Project-local structured logging. Writes to stderr by default."""

from __future__ import annotations

import logging
import sys

_CONFIGURED: set[str] = set()


def get_logger(scope: str) -> logging.Logger:
    name = f"mainstreet.{scope}"
    log = logging.getLogger(name)
    if name not in _CONFIGURED:
        handler = logging.StreamHandler(sys.stderr)
        formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        handler.setFormatter(formatter)
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = True  # pytest caplog needs propagate
        _CONFIGURED.add(name)
    return log
