"""`sdk.content` and `sdk.clients`: what each method sends, and how the answer is read."""

from __future__ import annotations

import pytest

from advertcafe_sdk import AdvertcafeNotFound

from fakes import FakeResponse, ok, sdk_with

API = "https://api.example.test/api/v1"
BASE = f"{API}/content/client/client-42"


def test_pages_list_and_get():
    sdk, session = sdk_with([ok([{"id": "p-1", "slug": "a-page"}]), ok({"id": "p-1", "versions": []})])
    assert sdk.content.pages.list() == [{"id": "p-1", "slug": "a-page"}]
    assert sdk.content.pages.get("p-1") == {"id": "p-1", "versions": []}
    assert [(c["method"], c["url"]) for c in session.calls] == [("GET", f"{BASE}/pages"),
                                                                ("GET", f"{BASE}/pages/p-1")]


def test_delivery_and_results():
    sdk, session = sdk_with([ok({"public_key": "pk-1"}), ok({"days": 7, "visits": 3})])
    assert sdk.content.delivery() == {"public_key": "pk-1"}
    assert sdk.content.results("p-1", days=7) == {"days": 7, "visits": 3}
    assert session.calls[0]["url"] == f"{BASE}/delivery"
    assert (session.calls[1]["url"], session.calls[1]["params"]) == (f"{BASE}/pages/p-1/results", {"days": 7})


def test_public_routes_need_only_the_public_key():
    sdk, session = sdk_with([ok([{"slug": "a-page"}]), ok({"slug": "a-page"}), ok({"slug": "a-page"}),
                             ok({"site": "https://example.test", "pages": []})], client_id=None)
    sdk.content.public_pages("pk-1")
    sdk.content.public_page("pk-1", "a-page", "el")
    sdk.content.public_page("pk-1", "a-page")
    assert sdk.content.export("pk-1") == {"site": "https://example.test", "pages": []}
    assert [(c["url"], c["params"]) for c in session.calls] == [
        (f"{API}/public/content/pk-1/pages", None),
        (f"{API}/public/content/pk-1/pages/a-page", {"locale": "el"}),
        (f"{API}/public/content/pk-1/pages/a-page", None),
        (f"{API}/public/content/pk-1/content.json", None),
    ]


def test_a_page_that_is_not_published_is_not_found():
    sdk, _ = sdk_with([FakeResponse(404, {"error": True, "ui_message": "No such page"})])
    with pytest.raises(AdvertcafeNotFound):
        sdk.content.public_page("pk-1", "gone", "en")


def test_clients_list_is_the_plain_list():
    sdk, session = sdk_with([ok([{"id": "c-1", "name": "Acme"}]), ok([])])
    assert sdk.clients.list() == [{"id": "c-1", "name": "Acme"}]
    sdk.clients.list(include_archived=True)
    assert session.calls[0]["url"] == f"{API}/accounts/clients"
    assert session.calls[0]["params"] == {"metrics": "0"}
    assert session.calls[1]["params"] == {"metrics": "0", "include_archived": "1"}
