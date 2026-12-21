"""The two pipeline nodes and their runtime, the light checks: no HTTP, no Serper, no jobs server.

    story                                                         checked
    ------------------------------------------------------------  ---------------------------------------------------
    1. a node's task is named from its key                        ext:serper_places -> core.pipeline.node.ext_serper_places
    2. the runtime declares one task per node                     tasks(jobs) on a fake jobs
    3. Serper searches as deep as it is told, never deeper        pages_of: given 5 -> 5; nothing or junk -> 1
    4. a retry never pays twice                                   work_key is the same for the same term
    5. Serper: places is a job: one input, no outputs, no settings and its input skips searched terms
    6. the search group names its lists by source                 country / search_group options_from, never a node
    7. the same place from two terms is two items                 item_key per term
"""
import pytest

pytest.importorskip("serper_sdk", reason="the [nodes] extra (needs Python 3.11+)")
pytest.importorskip("pamfilico_jobs", reason="the [nodes] extra")

from advertcafe_sdk.node_runtime import ExternalNode, NodeRuntime  # noqa: E402
from advertcafe_sdk.pipeline_nodes import search_group_places, serper_places  # noqa: E402


class FakeJobs:
    def __init__(self):
        self.declared = []

    def task(self, name, **options):
        def register(handler):
            self.declared.append(name)
            return handler
        return register


def test_a_task_is_named_from_the_key():
    node = ExternalNode({"key": "ext:serper_places"}, lambda sdk, placed: {})
    assert node.task == "core.pipeline.node.ext_serper_places"


def test_the_runtime_declares_one_task_per_node():
    jobs = FakeJobs()
    runtime = NodeRuntime([ExternalNode(search_group_places.SPEC, search_group_places.tick),
                           serper_places.node(serper=None, callback_url="http://core.test/api/v1/webhooks/serper")])
    assert runtime.tasks(jobs) == jobs.declared == ["core.pipeline.node.ext_search_group_places",
                                                    "core.pipeline.node.ext_serper_places"]


def test_serper_searches_as_deep_as_it_is_told():
    assert serper_places.pages_of({"with": {"pages": "5"}}) == 5
    assert serper_places.pages_of({"with": {}}) == 1
    assert serper_places.pages_of({}) == 1
    assert serper_places.pages_of({"with": {"pages": "lots"}}) == 1
    assert serper_places.pages_of({"with": {"pages": "0"}}) == 1


def test_a_retry_never_pays_twice():
    assert serper_places.work_key("t1") == serper_places.work_key("t1") == "ext-term-t1:places"


def test_serper_places_is_a_job_that_skips_searched_terms():
    spec = serper_places.SPEC
    assert not spec.get("outputs") and not spec.get("settings")
    assert [one["skips_searched"] for one in spec["inputs"]] == ["places"]


def test_the_search_group_names_its_lists_by_source():
    settings = {one["key"]: one for one in search_group_places.SPEC["settings"]}
    assert settings["country"]["options_from"] == "search_groups.places.country"
    assert settings["search_group"]["options_from"] == "search_groups.places.group"
    assert settings["search_group"]["within"] == "country"
    assert "settings_from" not in search_group_places.SPEC


def test_the_callback_goes_to_the_core_the_worker_works_for():
    assert serper_places.callback_url_of("http://backend:5000/") == "http://backend:5000/api/v1/webhooks/serper"
    assert not hasattr(serper_places, "CALLBACK_URL")  # no production address written into the node


class FakeSdk:
    """Answers the three calls the search group's tick makes, and remembers them."""
    def __init__(self, split):
        self.calls = []
        self.nodes = self.search_terms = self
        self.split = split

    def search_group_batch(self, node_id, **asked):
        self.calls.append(("search_group_batch", asked))
        return self.split

    def found(self, ids, kind):
        return {term_id: {"places": [{"cid": f"c-{term_id}"}]} for term_id in ids}

    def add_items(self, node_id, output, items):
        self.calls.append(("add_items", output, len(items)))

    def record_terms(self, node_id, ids, state):
        self.calls.append(("record_terms", state, ids))


def test_the_search_group_never_carries_its_whole_group():
    sdk = FakeSdk({"now": 25, "new": 25, "remaining": 8317, "completed": 2088,
                   "to_give": {"handed": ["h1"], "before": ["b1", "b2"]}, "more_to_give": False})
    done = search_group_places.tick(sdk, {"id": "n1", "settings": {"per_run": "25"}})
    assert sdk.calls[0] == ("search_group_batch", {"kind": "places", "per_run": 25,
                                                   "outputs": search_group_places.OUTPUTS, "give_at_most": 500})
    assert ("add_items", "places", 3) in sdk.calls
    assert ("record_terms", "placed", ["h1"]) in sdk.calls and ("record_terms", "reused", ["b1", "b2"]) in sdk.calls
    assert done["batch"] == 25 and done["places"] == {"terms": 3, "places": 3} and done["again_in"] == 60


def test_the_same_place_from_two_terms_is_two_items():
    place = {"cid": "123"}
    assert search_group_places.item_key("a", place) != search_group_places.item_key("b", place)


def test_the_search_pair_is_the_places_pair_for_google_search():
    group, serper = search_group_places.spec_for("search"), serper_places.spec_for("search")
    assert group["key"] == "ext:search_group_search" and serper["key"] == "ext:serper_search"
    assert [one["key"] for one in group["outputs"]] == ["to_run", "remaining", "completed", "results"]
    assert group["settings"][1]["options_from"] == "search_groups.search.group"
    assert serper["inputs"][0]["skips_searched"] == "search" and serper["asks_first"] is True
    assert serper_places.work_key("t1", "search") != serper_places.work_key("t1", "places")


def test_a_long_google_link_still_makes_a_key():
    long_link = "https://example.test/" + "a" * 400  # 2026-12-21: "items[12]: key is at most 255 characters"
    key = search_group_places.item_key("t1", {"link": long_link})
    assert len(key) <= 255 and key != search_group_places.item_key("t1", {"link": long_link + "b"})
    assert search_group_places.item_key("t1", {"link": "https://example.test/x"}) == "t1:https://example.test/x"


def test_rules_are_data_the_first_that_holds_wins():
    from advertcafe_sdk.pipeline_nodes import link_categories
    from advertcafe_sdk.rules import fact, not_

    assert (fact("website_kind") == "website") == {"fact": "website_kind", "eq": "website"}
    assert not_(fact("website").blank()) == {"not": {"fact": "website", "blank": True}}
    assert [one["output"] for one in link_categories.RULES] == ["not_checked", "website", "no_website", "social"]
    outputs = {one["key"] for one in link_categories.SPEC["outputs"]}
    assert {one["output"] for one in link_categories.RULES} | {link_categories.OTHERWISE} == outputs


class FakeSourceSdk:
    def __init__(self):
        self.calls = []
        self.nodes = self

    def source_leads(self, node_id, output):
        self.calls.append((node_id, output))
        return {output: 12530}


def test_source_asks_advert_cafe_to_save_the_leads_of_its_groups():
    from advertcafe_sdk.pipeline_nodes import source

    sdk = FakeSourceSdk()
    # enabled False: a node without asks_first has no switch and still runs (2026-12-21: it skipped every run)
    assert source.tick(sdk, {"id": "n1", "enabled": False, "settings": {}}) == {"leads": 12530, "again_in": 600}
    assert sdk.calls == [("n1", "leads")]
