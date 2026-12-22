"""A fake HTTP session: replays queued responses and records what was sent. No network."""

from __future__ import annotations

from advertcafe_sdk import AdvertcafeApiClient
from advertcafe_sdk.http import Transport
from advertcafe_sdk.namespace import Namespace

NOT_JSON = object()


class FakeResponse:
    def __init__(self, status_code: int, payload, *, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text or str(payload)
        self.content = b"" if payload is None else b"x"

    def json(self):
        if self._payload is NOT_JSON:
            raise ValueError("not json")
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self._responses = list(responses)
        self.calls = []

    def request(self, method, url, json=None, params=None, timeout=None):
        self.calls.append({"method": method, "url": url, "json": json, "params": params})
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def ok(data):
    return FakeResponse(200, {"data": data, "error": False})


def sdk_with(responses, *, client_id="client-42", retries=1, **transport_kwargs):
    """A client whose transport talks to a FakeSession; returns (sdk, session)."""
    session = FakeSession(responses)
    sdk = AdvertcafeApiClient("key-123", api_url="https://api.example.test", client_id=client_id)
    transport = Transport("https://api.example.test", "key-123", retries=retries, session=session,
                          **transport_kwargs)
    sdk._transport = transport
    _rewire(sdk, transport)
    return sdk, session


def _rewire(obj, transport):
    """Every namespace (and the parts hanging off one, like sdk.seo.actions) talks to the fake transport."""
    for value in vars(obj).values():
        if isinstance(value, Namespace):
            value._t = transport
            _rewire(value, transport)
