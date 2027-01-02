"""Every node is offered on the pipelines its inputs and outputs belong to: leads, competitors, or both (common)."""
import pytest

from advertcafe_sdk.pipeline_nodes import categories, scopes, worker

#: Raw nodes that work for leads: competitors have their own (Search group: competitor places, Competitor snippet score, …)
FOR_LEADS = {"ext:snippet_score", "ext:search_group_places", "ext:search_group_search", "ext:serper_places", "ext:serper_search"}


@pytest.fixture
def specs(monkeypatch):
    pytest.importorskip("serper_sdk")
    monkeypatch.setenv("SERPER_SERVICE_API_KEY", "test")
    monkeypatch.setenv("CRAWL_SERVICE_API_KEY", "test")
    return [node.spec for node in worker.nodes("http://core.test")]


def scope_that_fits(spec: dict) -> list[str]:
    kinds = {one.get("accepts") for one in spec["inputs"]} | {one.get("carries") for one in spec["outputs"]}
    if "lead" in kinds or spec["key"] in FOR_LEADS:
        return scopes.LEADS
    return scopes.COMPETITORS if "competitor" in spec["key"] else scopes.COMMON


def test_every_node_is_for_leads_for_competitors_or_common(specs):
    assert {spec["key"]: spec.get("scope") for spec in specs} == {spec["key"]: scope_that_fits(spec) for spec in specs}


def test_every_node_says_what_it_is_about(specs):
    assert {spec["key"]: spec.get("category") for spec in specs if spec.get("category") not in categories.ALL} == {}
