"""`sdk.pipelines.status`, and the nodes worker's Sentry."""

from __future__ import annotations

from advertcafe_sdk.pipeline_nodes import worker
from fakes import FakeResponse, sdk_with


def test_status_asks_for_that_canvas():
    status = {"state": "stuck", "stuck": 1, "nodes": [{"title": "Clean links (SDK)", "state": "not_picked_up"}]}
    sdk, session = sdk_with([FakeResponse(200, {"data": status})])
    assert sdk.pipelines.status("pipeline-7") == status
    call = session.calls[0]
    assert (call["method"], call["url"]) == ("GET", "https://api.example.test/api/v1/pipelines/pipeline-7/status")


def test_sentry_is_off_without_its_address(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    assert worker.start_sentry() is False


def test_the_same_logged_error_goes_out_once_an_hour(monkeypatch):
    monkeypatch.setattr(worker, "_last_sent", {})
    event = {"logger": "nodes", "logentry": {"message": "%s failed"}}
    assert worker.once_an_hour(event, {}) is event
    assert worker.once_an_hour(event, {}) is None
    assert worker.once_an_hour({"exception": {}}, {}) == {"exception": {}}
