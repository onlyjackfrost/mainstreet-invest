from mcp_servers.shared.errors import (
    DataSourceError,
    MainstreetError,
    NotFoundError,
    RateLimitError,
)
from mcp_servers.shared.errors import (
    ValidationError as MsValidationError,
)


def test_base_error_is_exception():
    assert issubclass(MainstreetError, Exception)


def test_subclasses_inherit_base():
    for cls in (DataSourceError, RateLimitError, NotFoundError, MsValidationError):
        assert issubclass(cls, MainstreetError)


def test_data_source_error_carries_source_name():
    err = DataSourceError(source="TWSE", message="server returned 503")
    assert err.source == "TWSE"
    assert "TWSE" in str(err)
    assert "503" in str(err)


def test_rate_limit_error_carries_retry_after():
    err = RateLimitError(source="EDGAR", retry_after_seconds=30)
    assert err.retry_after_seconds == 30


def test_not_found_includes_resource():
    err = NotFoundError(resource="ticker", identifier="ZZZZ")
    assert "ticker" in str(err)
    assert "ZZZZ" in str(err)
