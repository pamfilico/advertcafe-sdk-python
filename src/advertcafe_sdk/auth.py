"""`sdk.auth`: who the API key is.

    sdk.auth.me()     # GET /api/v1/auth/me
    # {"user_id": "…", "role": "owner", "permissions": {…}, "client_ids": […], …}
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class Auth(Namespace):
    def me(self) -> dict:
        """`GET /auth/me`: the caller, its role and what it may do. `AdvertcafeAuthError` when the
        key is wrong or revoked."""
        return self._t.get("/auth/me")
