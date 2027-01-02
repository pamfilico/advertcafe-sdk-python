"""`sdk.seo`: what each method sends, and how the answer is read."""

from __future__ import annotations

import pytest

from advertcafe_sdk import AdvertcafeError, AdvertcafeValidationError

from fakes import FakeResponse, ok, sdk_with

BASE = "https://api.example.test/api/v1/seo/client/client-42"


def sent(session, i=0):
    call = session.calls[i]
    return call["method"], call["url"], call["json"], call["params"]


# ---- audit runs -------------------------------------------------------------------------------------------------

RUN = {
    "source": "advertcafe-seo 0.1.0", "repo": "acme/site", "app": "web", "commit_sha": "8fab564d",
    "report_md": "# web",
    "actions": [{"key": "SHARE-03:/en/pricing", "kind": "technical", "title": "The pricing page has no share image"}],
}


def test_audit_run_create_posts_the_run_as_given():
    counts = {"new": 1, "still_open": 0, "fixed": 0, "came_back": 0, "dismissed": 0}
    sdk, session = sdk_with([FakeResponse(201, {"data": {"run_id": "run-1", "counts": counts}})])
    assert sdk.seo.audit_runs.create(RUN) == {"run_id": "run-1", "counts": counts}
    assert sent(session) == ("POST", f"{BASE}/audit-runs", RUN, None)


def test_audit_run_create_refused_is_a_validation_error():
    sdk, _ = sdk_with([FakeResponse(400, {"error": True, "ui_message": "Every action needs a key and a title"})])
    with pytest.raises(AdvertcafeValidationError) as excinfo:
        sdk.seo.audit_runs.create({"actions": [{"title": "no key"}]})
    assert excinfo.value.message == "Every action needs a key and a title"


def test_audit_runs_list_and_get():
    sdk, session = sdk_with([ok([{"id": "run-2"}, {"id": "run-1"}]), ok({"id": "run-1", "report_md": "# web"})])
    assert sdk.seo.audit_runs.list() == [{"id": "run-2"}, {"id": "run-1"}]
    assert sdk.seo.audit_runs.get("run-1")["report_md"] == "# web"
    assert sent(session, 0)[:2] == ("GET", f"{BASE}/audit-runs")
    assert sent(session, 1)[:2] == ("GET", f"{BASE}/audit-runs/run-1")


def test_another_client_by_keyword_and_ids_are_encoded():
    sdk, session = sdk_with([ok({})])
    sdk.seo.audit_runs.get("a/b", client="client 7")
    assert session.calls[0]["url"] == ("https://api.example.test/api/v1/seo/client/client%207"
                                       "/audit-runs/a%2Fb")


def test_no_client_anywhere_is_a_clear_error():
    sdk, _ = sdk_with([], client_id=None)
    with pytest.raises(AdvertcafeError) as excinfo:
        sdk.seo.actions.list()
    assert "client" in excinfo.value.message


# ---- actions (the server's /suggestions) ------------------------------------------------------------------------

def test_actions_list_add_and_set_status():
    sdk, session = sdk_with([
        ok([{"id": "s-1", "status": "open"}]),
        ok([{"id": "s-2", "title": "Get listed"}]),
        ok({"id": "s-1", "status": "done"}),
    ])
    assert sdk.seo.actions.list() == [{"id": "s-1", "status": "open"}]
    sdk.seo.actions.add([{"kind": "listing", "title": "Get listed"}])
    assert sdk.seo.actions.set_status("s-1", "done") == {"id": "s-1", "status": "done"}
    assert sent(session, 0)[:2] == ("GET", f"{BASE}/suggestions")
    assert sent(session, 1)[:3] == ("POST", f"{BASE}/suggestions", {"items": [{"kind": "listing",
                                                                                "title": "Get listed"}]})
    assert sent(session, 2)[:3] == ("PUT", f"{BASE}/suggestions/s-1", {"status": "done"})


# ---- target searches and the offering ---------------------------------------------------------------------------

def test_keywords_list_and_import_rows():
    listing = {"product": "booking software", "topic_words": [], "markets": [], "google_days": 28, "rows": []}
    sdk, session = sdk_with([ok(listing), ok({"saved": 2})])
    assert sdk.seo.keywords.list() == listing
    rows = [{"keyword": "booking software", "search_volume": 90, "cpc": 3.1, "competition": 0.4}]
    assert sdk.seo.keywords.import_rows("United Kingdom", "English", rows) == 2
    assert sent(session, 0)[:2] == ("GET", f"{BASE}/keywords")
    assert sent(session, 1)[:3] == ("POST", f"{BASE}/keywords/import",
                                    {"location_name": "United Kingdom", "language_name": "English", "rows": rows})


def test_keywords_suggested_keep_remove():
    sdk, session = sdk_with([ok({"saved": 1}), ok({"id": "k1", "source": "import"}), ok({"id": "k2", "removed": True})])
    rows = [{"keyword": "bug reporting tool", "search_volume": 320, "cpc": None, "competition": None}]
    assert sdk.seo.keywords.import_rows("United States", "English", rows, suggested=True) == 1
    assert sdk.seo.keywords.keep("k1") == {"id": "k1", "source": "import"}
    assert sdk.seo.keywords.remove("k2") == {"id": "k2", "removed": True}
    assert sent(session, 0)[:3] == ("POST", f"{BASE}/keywords/import", {"location_name": "United States",
                                    "language_name": "English", "rows": rows, "suggested": True})
    assert sent(session, 1)[:3] == ("PUT", f"{BASE}/keywords/k1", {"keep": True})
    assert sent(session, 2)[:2] == ("DELETE", f"{BASE}/keywords/k2")


def test_offering_get_and_put_unwrap_it():
    offering = {"product": "booking software", "topic_words": ["booking"]}
    sdk, session = sdk_with([ok({"offering": offering}), ok({"offering": offering})])
    assert sdk.seo.offering.get() == offering
    assert sdk.seo.offering.put(offering) == offering
    assert sent(session, 0)[:2] == ("GET", f"{BASE}/offering")
    assert sent(session, 1)[:3] == ("PUT", f"{BASE}/offering", {"offering": offering})


# ---- Search Console ---------------------------------------------------------------------------------------------

def test_search_console_sends_each_request_to_the_clients_own_site():
    sdk, session = sdk_with([ok({"site_url": "sc-domain:example.test"}), ok({"rows": []}), ok({"sitemaps": [{"path": "x"}]}),
                             ok({"verdict": "PASS"}), ok({"submitted": "s"}), ok({"deleted": "s"})])
    console = sdk.seo.search_console
    assert console.property() == "sc-domain:example.test"
    assert console.rows(["query", "page"], days=90) == {"rows": []}
    assert console.sitemaps() == [{"path": "x"}]
    assert console.inspect("https://example.test/")["verdict"] == "PASS"
    console.submit_sitemap("s")
    console.remove_sitemap("s")
    site = "https://api.example.test/api/v1/google-search-console/client/client-42"
    assert [sent(session, i) for i in range(6)] == [
        ("GET", f"{site}/property", None, None),
        ("GET", f"{site}/rows", None, {"dimensions": "query,page", "days": 90}),
        ("GET", f"{site}/sitemaps", None, None),
        ("POST", f"{site}/inspect", {"url": "https://example.test/"}, None),
        ("POST", f"{site}/sitemaps", {"feedpath": "s"}, None),
        ("DELETE", f"{site}/sitemaps", None, {"feedpath": "s"})]
