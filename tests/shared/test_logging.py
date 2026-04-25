import json
import logging
import pytest

from mcp_servers.shared.logging import get_logger


def test_logger_uses_scope_in_name():
    log = get_logger("tw_market")
    assert log.name == "mainstreet.tw_market"


def test_logger_writes_structured_to_handler(caplog):
    log = get_logger("tw_market")
    with caplog.at_level(logging.INFO, logger="mainstreet.tw_market"):
        log.info("fetched", extra={"ticker": "2330.TW", "ms": 120})
    record = caplog.records[-1]
    assert record.message == "fetched"
    assert getattr(record, "ticker") == "2330.TW"
    assert getattr(record, "ms") == 120
