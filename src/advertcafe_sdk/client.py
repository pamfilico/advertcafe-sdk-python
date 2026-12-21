"""The entry point: `AdvertcafeApiClient`.

One object, one API key, one namespace per backend domain. The SDK knows one address, production;
any other server is passed in as `api_url` (or set in ADVERTCAFE_API_URL):

    AdvertcafeApiClient(api_key)                                        # https://api.advert.cafe
    AdvertcafeApiClient(api_key, api_url="http://api.advertcafe.local") # the local suite
    AdvertcafeApiClient.from_env()     # ADVERTCAFE_API_KEY; ADVERTCAFE_API_URL, _CLIENT_ID when set

    sdk.health()                       # the server answers AND the key is accepted
"""

from __future__ import annotations

import os

from advertcafe_sdk import config
from advertcafe_sdk.auth import Auth
from advertcafe_sdk.errors import AdvertcafeError
from advertcafe_sdk.http import Transport
from advertcafe_sdk.nodes import Nodes
from advertcafe_sdk.search_terms import SearchTerms


class AdvertcafeApiClient:
    def __init__(self, api_key: str, *, api_url: str = config.API_URL, client_id: str | None = None,
                 timeout: int = 60, retries: int = 3, auth_header: str | None = None,
                 extra_headers: dict | None = None, on_response=None):
        """``api_url``: the server, without /api/v1; production unless given. ``retries``: attempts
        on 429/502/503/504 and connection errors, for every method; pass ``retries=1`` where a
        repeated POST would do harm. ``auth_header``, ``extra_headers``, ``on_response``: see
        ``Transport``."""
        self._transport = Transport(api_url, api_key, timeout=timeout, retries=retries,
                                    auth_header=auth_header, extra_headers=extra_headers,
                                    on_response=on_response)
        #: The client this key works for. Namespaces address it when no `client=` is passed.
        self.client_id = client_id
        #: Who the key is (`auth.me()`).
        self.auth = Auth(self._transport, client_id)
        #: External pipeline nodes: register types, read what comes in, write outputs.
        self.nodes = Nodes(self._transport, client_id)
        #: The search terms of the client's search groups.
        self.search_terms = SearchTerms(self._transport, client_id)

    @property
    def api_url(self) -> str:
        return self._transport.api_url

    @classmethod
    def from_env(cls, **kwargs) -> "AdvertcafeApiClient":
        """From `<PREFIX>_API_KEY` (required), `<PREFIX>_API_URL` (production when unset) and
        `<PREFIX>_CLIENT_ID` (optional).

        Raises when the key is missing: a clear failure now beats a 401 deep in a job later.
        """
        key_name = f"{config.ENV_PREFIX}_API_KEY"
        api_key = os.getenv(key_name, "").strip()
        if not api_key:
            raise AdvertcafeError(f"missing environment: {key_name}")
        api_url = os.getenv(f"{config.ENV_PREFIX}_API_URL", "").strip() or config.API_URL
        client_id = os.getenv(f"{config.ENV_PREFIX}_CLIENT_ID", "").strip() or None
        return cls(api_key, api_url=api_url, client_id=client_id, **kwargs)

    def health(self) -> dict:
        """Two calls that prove the SDK can work: `GET /health` (the server answers) and
        `GET /auth/me` (the key is accepted). Raises `AdvertcafeAuthError` when the key is refused.

            {"api_url": "http://api.advertcafe.local", "server": "healthy",
             "key": "accepted", "user_id": "…", "role": "owner"}
        """
        server = self._transport.get("/health")
        me = self.auth.me()
        return {
            "api_url": self.api_url,
            "server": server.get("status") if isinstance(server, dict) else server,
            "key": "accepted",
            "user_id": me.get("user_id"),
            "role": me.get("role"),
        }

    def request(self, method: str, path: str, *, json_body: dict | None = None,
                params: dict | None = None, timeout: int | None = None):
        """Any route, by its path under /api/v1 (`request("GET", "/health")`), for routes no
        namespace wraps yet. Returns the envelope's `data`; raises the typed errors."""
        if not path.startswith("/"):
            path = "/" + path
        return self._transport.request(method.upper(), path, json_body=json_body,
                                       params=params, timeout=timeout)

    def __repr__(self) -> str:  # never print the key
        return f"AdvertcafeApiClient(api_url={self.api_url!r}, client_id={self.client_id!r})"
