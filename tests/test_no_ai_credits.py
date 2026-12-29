"""advert.cafe answers "switched_off" (no AI credits left): every node that asks the AI tells it to switch the node off,
with the reason, and does not ask to run again."""
import pytest

from advertcafe_sdk import node_runtime
from advertcafe_sdk.node_runtime import NodeRuntime
from advertcafe_sdk.pipeline_nodes import (ask_homepage, competitor_snippet_score, homepage_score, lead_snippet_score,
                                           snippet_score)

WHY = "OpenAI has no credits left."
AI_NODES = [module.NODE for module in (snippet_score, competitor_snippet_score, lead_snippet_score, homepage_score,
                                       ask_homepage)]


class FakeNodes:
    """advert.cafe without credits: whatever is asked of the AI is refused."""

    def __init__(self, node_type):
        self.node_type, self.reports = node_type, []

    def get(self, node_id):
        return {"id": node_id, "type": self.node_type, "enabled": True, "settings": {}}

    def refuse(self, *_, **__):
        return {"switched_off": WHY, "on_the_way": 3, "sent": {}}

    snippet_scores = score_leads_coming_in = score_homepages = ask_homepage_questions = refuse

    def sort(self, *_, **__):
        return {"counts": {"scored": 3}, "took_ms": 1}

    def ran(self, node_id, error=None, again_in=None, switch_off=False):
        self.reports.append({"error": error, "again_in": again_in, "switch_off": switch_off})


@pytest.mark.parametrize("node", AI_NODES, ids=lambda node: node.key)
def test_an_ai_node_without_credits_is_switched_off(monkeypatch, node):
    fake = FakeNodes(node.key)
    monkeypatch.setattr(node_runtime, "AdvertcafeApiClient", lambda *_, **__: type("Sdk", (), {"nodes": fake})())
    result = NodeRuntime([node]).handle({"token": "t", "client_id": "c", "node_id": "n1"})
    assert result["again_in"] is None
    assert fake.reports == [{"error": WHY, "again_in": None, "switch_off": True}]
