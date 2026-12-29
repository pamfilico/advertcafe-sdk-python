"""Lead snippet score and Score threshold, against a fake advert.cafe."""
from advertcafe_sdk.pipeline_nodes import lead_snippet_score, score_threshold


class FakeNodes:
    def __init__(self, scoring=None):
        self.scoring, self.scored, self.sorted = scoring or {}, [], []

    def score_leads_coming_in(self, node_id, signal, prompt, rescore=False):
        self.scored.append((signal, prompt, rescore))
        return self.scoring

    def sort(self, node_id, rules, otherwise=None):
        self.sorted.append((rules, otherwise))
        return {"counts": {"scored": 3}, "took_ms": 1}


def sdk_with(nodes):
    return type("Sdk", (), {"nodes": nodes})()


def node(enabled=True, **settings):
    return {"id": "n1", "enabled": enabled, "settings": settings}


def test_switched_off_it_only_sorts():
    nodes = FakeNodes()
    report = lead_snippet_score.tick(sdk_with(nodes), node(enabled=False))
    assert nodes.scored == [] and report["scored"] == 3 and "again_in" not in report
    assert nodes.sorted[0][1] is None  # a lead without a score waits


def test_switched_on_it_sends_and_looks_again_soon():
    nodes = FakeNodes({"on_the_way": 0, "to_collect": 0, "sent": {"sent": 40, "by_rule": 1, "failed": 0}})
    report = lead_snippet_score.tick(sdk_with(nodes), node(schema="v7", rescore="on"))
    assert nodes.scored == [("lead_snippet", "v7", True)]
    assert report["sent"] == 40 and report["again_in"] == lead_snippet_score.SOON
    assert nodes.sorted[0][0][0]["when"] == {"score": "lead_snippet:v7", "current": True, "scored": True}


def test_no_credits_switches_it_off_and_still_sorts():
    nodes = FakeNodes({"switched_off": "OpenAI has no credits left", "on_the_way": 5})
    report = lead_snippet_score.tick(sdk_with(nodes), node())
    assert report["switched_off"] == "OpenAI has no credits left" and report["scored"] == 3 and "again_in" not in report


def test_threshold_rules_for_leads_and_results():
    nodes = FakeNodes()
    score_threshold.LEADS.tick(sdk_with(nodes), node(threshold="70", score="lead_homepage:any"))
    score_threshold.RESULTS.tick(sdk_with(nodes), node())
    (lead_rules, lead_rest), (result_rules, result_rest) = nodes.sorted
    assert lead_rules[0] == {"output": "above", "when": {"score": "lead_homepage:any", "at_least": 0.7}}
    assert result_rules[1] == {"output": "below", "when": {"data": "snippet_score.probability", "below": 0.5}}
    assert lead_rest == result_rest == "none"
