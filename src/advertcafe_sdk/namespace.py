"""The base every namespace hangs off: one transport, and the client it addresses by default.

One namespace per backend domain, one method per route, named in the app's words.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from advertcafe_sdk import config
from advertcafe_sdk.errors import AdvertcafeError


def seg(value: Any) -> str:
    """One URL path segment, encoded (an id, a slug)."""
    return quote(str(value), safe="")


class Namespace:
    def __init__(self, transport, default_client: str | None = None):
        self._t = transport
        self._default_client = default_client

    def _client(self, client: str | None) -> str:
        ref = client or self._default_client
        if not ref:
            raise AdvertcafeError(
                f"no client given and the client has no client_id: pass client= or set "
                f"{config.ENV_PREFIX}_CLIENT_ID"
            )
        return seg(ref)
