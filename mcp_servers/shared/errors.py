"""Error hierarchy for mainstreet-invest MCP servers."""

from __future__ import annotations


class MainstreetError(Exception):
    """Base for all mainstreet-invest errors."""


class DataSourceError(MainstreetError):
    """Upstream API returned an unexpected response."""

    def __init__(self, source: str, message: str) -> None:
        self.source = source
        super().__init__(f"[{source}] {message}")


class RateLimitError(DataSourceError):
    """Upstream API rate-limited us."""

    def __init__(self, source: str, retry_after_seconds: int | None = None) -> None:
        self.retry_after_seconds = retry_after_seconds
        msg = "rate limit hit"
        if retry_after_seconds is not None:
            msg += f"; retry after {retry_after_seconds}s"
        super().__init__(source=source, message=msg)


class NotFoundError(MainstreetError):
    """Requested resource does not exist upstream."""

    def __init__(self, resource: str, identifier: str) -> None:
        self.resource = resource
        self.identifier = identifier
        super().__init__(f"{resource} not found: {identifier}")


class ValidationError(MainstreetError):
    """Local validation of upstream payload failed."""
