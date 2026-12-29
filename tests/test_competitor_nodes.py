"""The competitor pair: Search group and Serper, for places and search."""
import pytest

pytest.importorskip("serper_sdk", reason="the [nodes] extra (needs Python 3.11+)")

from advertcafe_sdk.pipeline_nodes import search_group_competitors, serper_competitors  # noqa: E402


class FakeNodes:
    def __init__(self, terms=(), sent=()):
        self.waiting, self.sent, self.recorded, self.items = list(terms), list(sent), [], []

    def coming_in(self, node_id, limit):
        return self.waiting

    def terms(self, node_id, state):
        return {"ids": self.sent}

    def record_terms(self, node_id, term_ids, state):
        self.recorded.append((state, list(term_ids)))

    def add_items(self, node_id, output, items):
        self.items += items


class FakeTable:
    def __init__(self, found=None):
        self.saved, self.results = [], found or {}

    def save(self, term_id, results):
        self.saved.append((term_id, results))

    def found(self, term_ids):
        return self.results


class FakeSdk:
    client_id = "c1"

    def __init__(self, nodes, found=None):
        self.nodes = nodes
        # no lead tables at all: touching one fails the test
        self.serper = type("Serper", (), {"competitor_search": FakeTable(found), "competitor_places": FakeTable()})()


class FakeSerper:
    def __init__(self, work=None, balance=100):
        self.created = []
        self.providers = type("Providers", (), {"credits": lambda _self: {"balance": balance}})()
        self.batches = type("Batches", (), {"create": lambda _self, kind, works, **sent_with: self.created.extend(works) or {}})()
        self.works = type("Works", (), {"by_key": lambda _self, key: work})()


ON = {"id": "n1", "enabled": True, "settings": {}}


def test_they_are_offered_on_competitor_pipelines_only_and_serper_starts_off():
    for kind in ("places", "search"):
        assert search_group_competitors.spec_for(kind)["scope"] == ["competitors"]
        assert serper_competitors.spec_for(kind)["scope"] == ["competitors"]
        assert serper_competitors.spec_for(kind)["asks_first"] is True


def test_a_term_with_no_country_is_searched_and_one_with_an_unknown_country_is_not():
    nodes = FakeNodes([{"id": "t1", "query_sent": "bug tool", "country": None, "gl": None, "with": {"pages": "3"}},
                       {"id": "t2", "query_sent": "bug tool", "country": "greece", "gl": "gr"},
                       {"id": "t3", "query_sent": "bug tool", "country": "nowhere", "gl": None}])
    serper = FakeSerper()
    serper_competitors.tick(FakeSdk(nodes), serper, ON, "http://core.test/cb", "search")
    assert [work["input"] for work in serper.created] == [{"q": "bug tool", "pages": 3},
                                                          {"q": "bug tool", "pages": 1, "gl": "gr"}]
    assert nodes.recorded == [("sent", ["t1", "t2"]), ("failed", ["t3"])]


def test_switched_off_it_sends_nothing():
    serper = FakeSerper()
    nodes = FakeNodes([{"id": "t1", "query_sent": "bug tool", "gl": None}])
    assert serper_competitors.tick(FakeSdk(nodes), serper, {**ON, "enabled": False}, "", "search") == {
        "skipped": "switched off"}
    assert serper.created == []


def test_what_came_back_is_saved_as_competitor_results():
    results = [{"page": 1, "position": 1, "link": "https://a.com"}]
    sdk = FakeSdk(FakeNodes(sent=["t1"]))
    serper_competitors.tick(sdk, FakeSerper({"state": "done", "result": {"results": results}}), ON, "", "search")
    assert sdk.serper.competitor_search.saved == [("t1", results)] and sdk.serper.competitor_places.saved == []


def test_the_search_group_gives_the_saved_competitor_results():
    nodes = FakeNodes()
    sdk = FakeSdk(nodes, {"t1": [{"page": 1, "position": 1, "link": "https://a.com", "result_id": "r1"}]})
    assert search_group_competitors.give_results(sdk, "n1", ["t1", "t2"], "search") == {"terms": 2, "results": 1}
    assert nodes.items[0]["key"] == "t1:https://a.com" and nodes.items[0]["data"]["search_term_id"] == "t1"
    assert nodes.recorded == [("placed", ["t1", "t2"])]


def test_the_competitor_score_asks_for_the_competitor_schema_and_looks_again_while_answers_are_due():
    from advertcafe_sdk.pipeline_nodes import competitor_snippet_score as score
    asked = []
    report = {"scored": 0, "sent": 5, "on_the_way": 5}
    nodes = type("Nodes", (), {"snippet_scores": lambda _self, node_id, outputs, most, signal: asked.append(signal) or dict(report)})()
    sdk = type("Sdk", (), {"nodes": nodes})()
    assert score.tick(sdk, ON)["again_in"] == score.SOON and asked == ["competitor_snippet"]
    report.clear()
    report["not_sent"] = "no prompt chosen and the client has none"
    assert "again_in" not in score.tick(sdk, ON)
    assert score.SPEC["scope"] == ["competitors"] and score.SPEC["asks_first"] is True


def test_with_no_serper_credits_it_sends_nothing_and_asks_to_be_switched_off():
    nodes = FakeNodes([{"id": "t1", "query_sent": "bug tool", "gl": None, "country": None, "with": {}}])
    serper = FakeSerper(balance=0)
    answer = serper_competitors.tick(FakeSdk(nodes), serper, ON, "https://core/hook", "search")
    assert "no credits left" in answer["switched_off"]
    assert serper.created == [] and nodes.recorded == []


def test_the_competitor_score_passes_on_that_openai_has_no_credits():
    from advertcafe_sdk.pipeline_nodes import competitor_snippet_score as score
    report = {"switched_off": "OpenAI has no credits left", "by_rule": 3, "on_the_way": 2}
    nodes = type("Nodes", (), {"snippet_scores": lambda *_, **__: dict(report)})()
    assert score.tick(type("Sdk", (), {"nodes": nodes})(), ON) == report
