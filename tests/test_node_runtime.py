"""NodeRuntime.handle: a run that fails anywhere tells advert.cafe, and asks to run again soon."""
import pytest

from advertcafe_sdk import node_runtime
from advertcafe_sdk.node_runtime import RETRY_IN, ExternalNode, NodeRuntime


class FakeNodes:
    def __init__(self, get_fails=False):
        self.get_fails, self.reports = get_fails, []

    def get(self, node_id):
        if self.get_fails:
            raise RuntimeError("No such external node.")
        return {"id": node_id, "type": "ext:test"}

    def ran(self, node_id, error=None, again_in=None, switch_off=False):
        self.reports.append((node_id, error, again_in, "off") if switch_off else (node_id, error, again_in))


@pytest.fixture
def nodes(monkeypatch):
    fake = FakeNodes()
    monkeypatch.setattr(node_runtime, "AdvertcafeApiClient", lambda *_, **__: type("Sdk", (), {"nodes": fake})())
    return fake


RUN = {"token": "t", "client_id": "c", "node_id": "n1"}


def failing_tick(sdk, node):
    raise ValueError("boom")


def test_a_failure_reading_the_node_is_reported_and_retried_soon(nodes):
    nodes.get_fails = True
    with pytest.raises(RuntimeError):
        NodeRuntime([ExternalNode({"key": "ext:test"}, failing_tick)]).handle(RUN)
    assert nodes.reports == [("n1", "RuntimeError: No such external node.", RETRY_IN)]


def test_a_failing_tick_is_reported_and_retried_soon(nodes):
    with pytest.raises(ValueError):
        NodeRuntime([ExternalNode({"key": "ext:test"}, failing_tick)]).handle(RUN)
    assert nodes.reports == [("n1", "ValueError: boom", RETRY_IN)]


def test_a_good_tick_reports_no_error(nodes):
    NodeRuntime([ExternalNode({"key": "ext:test"}, lambda sdk, node: {"again_in": 45})]).handle(RUN)
    assert nodes.reports == [("n1", None, 45)]


def test_a_tick_that_cannot_go_on_switches_the_node_off_and_says_why(nodes):
    tick = ExternalNode({"key": "ext:test"}, lambda sdk, node: {"switched_off": "no credits left", "again_in": 45})
    assert NodeRuntime([tick]).handle(RUN)["again_in"] is None
    assert nodes.reports == [("n1", "no credits left", None, "off")]
