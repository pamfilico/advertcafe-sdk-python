"""The HTTP layer: one session, one key, typed errors, retries only where they help.

- The key goes in `Authorization: Bearer <key>` by default. A transport that picked another header
  from one app's key prefix, copied into a second app's SDK, sent every request with a header that
  app ignores: every call was a 401. `auth_header="<Name>"` sends the raw key in that header
  instead, for an API that wants it there.
- Errors carry the app's names (`errors.py`), never a CLI framework's.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import requests

from advertcafe_sdk import config
from advertcafe_sdk.errors import (
    AdvertcafeAuthError,
    AdvertcafeError,
    AdvertcafeNotFound,
    AdvertcafeServerError,
    AdvertcafeValidationError,
)

#: Retried statuses: a rate limit and a server or proxy that wobbled. Any other 4xx never is:
#: a bad request retried is a bad request twice.
RETRY_STATUS = frozenset({429, 502, 503, 504})

DEFAULT_TIMEOUT = 60
DEFAULT_RETRIES = 3


class Transport:
    """Talks to `<api_url>/api/v1/...` with one API key."""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        *,
        timeout: int = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        session: requests.Session | None = None,
        auth_header: str | None = None,
        extra_headers: dict | None = None,
        on_response=None,
    ):
        """``auth_header``: left out, the key is sent as ``Authorization: Bearer <key>``. Given,
        the raw key is sent in that header.

        ``on_response(method, path, status, elapsed_ms)``: called after every HTTP response, for
        callers that log or time requests.
        """
        if not api_url:
            raise AdvertcafeError(f"api_url is required (e.g. {config.API_URL})")
        if not api_key:
            raise AdvertcafeError(f"api_key is required (a {config.APP_NAME} key, {config.KEY_PREFIX}…)")
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout
        self.retries = max(1, retries)
        self._session = session or requests.Session()
        if auth_header:
            self._session.headers.update({auth_header: api_key})
        else:
            self._session.headers.update({"Authorization": f"Bearer {api_key}"})
        self._session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": config.USER_AGENT,
        })
        if extra_headers:
            self._session.headers.update(extra_headers)
        self._on_response = on_response

    def url(self, path: str) -> str:
        return f"{self.api_url}/api/v1{path}"

    def request(self, method: str, path: str, *, json_body: dict | None = None,
                params: dict | None = None, timeout: int | None = None) -> Any:
        """One call, retried on the statuses where a retry can help, and when advert.cafe was not reached; a write
        that ran out of time is not sent again. Returns the envelope's `data`."""
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            started = time.perf_counter()
            try:
                response = self._session.request(
                    method, self.url(path), json=json_body, params=params,
                    timeout=timeout or self.timeout,
                )
            except requests.RequestException as exc:
                last_error = AdvertcafeError(f"could not reach {self.api_url}: {exc}")
                # A write that got no answer in time is probably still running there: sent again, both run at once
                # (2027-01-02: three copies of one two-minute write kept advert.cafe's two workers busy)
                still_running = isinstance(exc, requests.ReadTimeout) and method.upper() != "GET"
                if attempt < self.retries and not still_running:
                    time.sleep(min(2 ** attempt, 8))
                    continue
                raise last_error from exc

            if self._on_response is not None:
                self._on_response(method, path, response.status_code,
                                  round((time.perf_counter() - started) * 1000, 1))
            if response.status_code in RETRY_STATUS and attempt < self.retries:
                time.sleep(min(2 ** attempt, 8))
                continue
            return self.read(response)

        raise last_error or AdvertcafeError("request failed")

    @staticmethod
    def read(response: requests.Response) -> Any:
        """The fleet's standard envelope (`data`, `ui_message`, `error`) to a value or a typed error."""
        status = response.status_code
        content = getattr(response, "content", None)
        if content is not None and not content and status < 400:
            return None
        try:
            body = response.json()
        except ValueError:
            raise AdvertcafeError(f"non-JSON response ({status}): {response.text[:200]}",
                             status_code=status) from None
        if not isinstance(body, dict):
            body = {"data": body}

        message = body.get("ui_message") or body.get("message") or body.get("error_message") or ""
        if status in (401, 403):
            raise AdvertcafeAuthError(message or f"{config.APP_NAME} refused the API key",
                                 status_code=status, payload=body)
        if status == 404:
            raise AdvertcafeNotFound(message or "not found", status_code=status, payload=body)
        if status in (400, 422):
            raise AdvertcafeValidationError(message or "request refused", status_code=status, payload=body)
        if status >= 500:
            raise AdvertcafeServerError(message or f"server error ({status})", status_code=status,
                                   payload=body)
        # Some endpoints answer 200 with `error: true`; the status alone is not the check.
        if status >= 400 or body.get("error") is True:
            raise AdvertcafeError(message or f"request failed ({status})", status_code=status, payload=body)

        return body.get("data", body)

    def get(self, path: str, **kw):
        return self.request("GET", path, **kw)

    def post(self, path: str, json_body: dict | None = None, **kw):
        return self.request("POST", path, json_body=json_body or {}, **kw)

    def put(self, path: str, json_body: dict | None = None, **kw):
        return self.request("PUT", path, json_body=json_body or {}, **kw)

    def upload(self, path: str, file_path) -> Any:
        """One file, as the form field ``file``. Sent once: a file is not worth a repeated POST."""
        with open(file_path, "rb") as opened:
            try:
                response = self._session.request("POST", self.url(path), files={"file": (Path(file_path).name, opened)},
                                                 headers={"Content-Type": None}, timeout=self.timeout)
            except requests.RequestException as exc:
                raise AdvertcafeError(f"could not reach {self.api_url}: {exc}") from exc
        return self.read(response)

    def patch(self, path: str, json_body: dict | None = None, **kw):
        return self.request("PATCH", path, json_body=json_body or {}, **kw)

    def delete(self, path: str, **kw):
        return self.request("DELETE", path, **kw)
