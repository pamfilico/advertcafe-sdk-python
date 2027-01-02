"""The transport and the client: what every app SDK made from the template must keep doing."""

from __future__ import annotations

import pytest
import requests

from advertcafe_sdk import (
    API_URL,
    AdvertcafeApiClient,
    AdvertcafeAuthError,
    AdvertcafeError,
    AdvertcafeNotFound,
    AdvertcafeServerError,
    AdvertcafeValidationError,
)
from advertcafe_sdk.http import Transport

from fakes import NOT_JSON, FakeResponse, FakeSession, ok, sdk_with


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("advertcafe_sdk.http.time.sleep", lambda _seconds: None)


# ---- construction -----------------------------------------------------------------------

def test_requires_api_url_and_key():
    with pytest.raises(AdvertcafeError):
        Transport("", "key")
    with pytest.raises(AdvertcafeError):
        Transport("https://api.example.test", "")


def test_production_is_the_only_address_it_knows():
    assert API_URL == "https://api.advert.cafe"
    assert AdvertcafeApiClient("k").api_url == API_URL


def test_api_url_overrides_production():
    sdk = AdvertcafeApiClient("k", api_url="http://api.advertcafe.local/")
    assert sdk.api_url == "http://api.advertcafe.local"


def test_from_env_needs_only_the_key_and_defaults_to_production(monkeypatch):
    monkeypatch.delenv("ADVERTCAFE_API_URL", raising=False)
    monkeypatch.delenv("ADVERTCAFE_API_KEY", raising=False)
    with pytest.raises(AdvertcafeError) as excinfo:
        AdvertcafeApiClient.from_env()
    assert "ADVERTCAFE_API_KEY" in str(excinfo.value)
    monkeypatch.setenv("ADVERTCAFE_API_KEY", "key-123")
    assert AdvertcafeApiClient.from_env().api_url == API_URL


def test_from_env_reads_url_and_client(monkeypatch):
    monkeypatch.setenv("ADVERTCAFE_API_URL", "http://localhost:5050/")
    monkeypatch.setenv("ADVERTCAFE_API_KEY", "key-123")
    monkeypatch.setenv("ADVERTCAFE_CLIENT_ID", "client-42")
    sdk = AdvertcafeApiClient.from_env()
    assert sdk.api_url == "http://localhost:5050"
    assert sdk.client_id == "client-42"


def test_repr_never_shows_the_key():
    sdk = AdvertcafeApiClient("secret-key-123", client_id="client-42")
    assert "secret-key-123" not in repr(sdk)


# ---- health -------------------------------------------------------------------------------

def test_health_calls_health_then_auth_me():
    sdk, session = sdk_with([
        FakeResponse(200, {"service": "api_v1", "status": "healthy"}),
        ok({"user_id": "user-1", "role": "owner"}),
    ])
    assert sdk.health() == {"api_url": "https://api.example.test", "server": "healthy",
                            "key": "accepted", "user_id": "user-1", "role": "owner"}
    assert [c["url"] for c in session.calls] == [
        "https://api.example.test/api/v1/health", "https://api.example.test/api/v1/auth/me"]


def test_health_raises_when_the_key_is_refused():
    sdk, _ = sdk_with([
        FakeResponse(200, {"status": "healthy"}),
        FakeResponse(401, {"error": True, "ui_message": "Unauthorized"}),
    ])
    with pytest.raises(AdvertcafeAuthError):
        sdk.health()


# ---- the key ------------------------------------------------------------------------------

def test_key_is_sent_as_bearer_by_default():
    session = FakeSession([])
    Transport("https://api.example.test", "key-123", session=session)
    assert session.headers["Authorization"] == "Bearer key-123"


def test_auth_header_sends_the_raw_key_there_instead():
    session = FakeSession([])
    Transport("https://api.example.test", "key-123", session=session, auth_header="X-Api-Key")
    assert session.headers["X-Api-Key"] == "key-123"
    assert "Authorization" not in session.headers


# ---- requests and answers ---------------------------------------------------------------

def test_path_goes_under_api_v1_and_envelope_is_unwrapped():
    sdk, session = sdk_with([ok({"status": "ok"})])
    assert sdk.request("GET", "health") == {"status": "ok"}
    assert session.calls[0]["url"] == "https://api.example.test/api/v1/health"


def test_a_bare_list_answer_is_returned_as_is():
    sdk, _ = sdk_with([FakeResponse(200, [1, 2])])
    assert sdk.request("GET", "/things") == [1, 2]


def test_empty_success_is_none():
    sdk, _ = sdk_with([FakeResponse(204, None)])
    assert sdk.request("DELETE", "/things/1") is None


@pytest.mark.parametrize("status, error", [
    (401, AdvertcafeAuthError), (403, AdvertcafeAuthError), (404, AdvertcafeNotFound),
    (400, AdvertcafeValidationError), (422, AdvertcafeValidationError), (500, AdvertcafeServerError),
])
def test_status_becomes_a_typed_error_with_the_server_message(status, error):
    sdk, _ = sdk_with([FakeResponse(status, {"ui_message": "said the server", "error": True})])
    with pytest.raises(error) as excinfo:
        sdk.request("GET", "/things")
    assert excinfo.value.status_code == status
    assert excinfo.value.message == "said the server"


def test_error_true_on_a_200_is_an_error():
    sdk, _ = sdk_with([FakeResponse(200, {"error": True, "ui_message": "no"})])
    with pytest.raises(AdvertcafeError):
        sdk.request("GET", "/things")


def test_non_json_is_an_error():
    sdk, _ = sdk_with([FakeResponse(200, NOT_JSON, text="<html>")])
    with pytest.raises(AdvertcafeError):
        sdk.request("GET", "/things")


# ---- retries ------------------------------------------------------------------------------

def test_503_is_retried_then_succeeds():
    sdk, session = sdk_with([FakeResponse(503, {}), ok("done")], retries=3)
    assert sdk.request("GET", "/things") == "done"
    assert len(session.calls) == 2


def test_400_is_never_retried():
    sdk, session = sdk_with([FakeResponse(400, {"error": True})], retries=3)
    with pytest.raises(AdvertcafeValidationError):
        sdk.request("POST", "/things")
    assert len(session.calls) == 1


def test_connection_error_is_retried_then_raised():
    boom = requests.ConnectionError("down")
    sdk, session = sdk_with([boom, boom], retries=2)
    with pytest.raises(AdvertcafeError):
        sdk.request("GET", "/things")
    assert len(session.calls) == 2


@pytest.mark.parametrize("method, calls", [("GET", 2), ("PUT", 1), ("POST", 1)])
def test_only_a_read_is_sent_again_when_no_answer_came_in_time(method, calls):
    """The server may still be working on a write: a second copy would run beside the first."""
    late = requests.ReadTimeout("read timed out")
    sdk, session = sdk_with([late, late], retries=2)
    with pytest.raises(AdvertcafeError):
        sdk.request(method, "/things")
    assert len(session.calls) == calls


def test_a_write_that_never_reached_the_server_is_sent_again():
    sdk, session = sdk_with([requests.ConnectTimeout("no route"), ok("done")], retries=2)
    assert sdk.request("PUT", "/things") == "done"
    assert len(session.calls) == 2
