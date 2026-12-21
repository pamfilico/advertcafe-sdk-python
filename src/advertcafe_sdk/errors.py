"""What can go wrong, as types rather than strings.

Typed because callers act differently on each: a 401 is a misconfiguration and should stop the
process, a 404 is an answer, a 5xx may be worth trying again later.
"""

from __future__ import annotations


class AdvertcafeError(Exception):
    """Base for everything this package raises."""

    def __init__(self, message: str, *, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload or {}


class AdvertcafeAuthError(AdvertcafeError):
    """401/403: the key is wrong, revoked, or not allowed this client or route. Never retried."""


class AdvertcafeNotFound(AdvertcafeError):
    """404: no such thing, or not visible to this key."""


class AdvertcafeValidationError(AdvertcafeError):
    """400/422: the request was refused as sent. Retrying the same request will not help."""


class AdvertcafeServerError(AdvertcafeError):
    """5xx after the retries ran out: the server failed, the request may be fine."""
