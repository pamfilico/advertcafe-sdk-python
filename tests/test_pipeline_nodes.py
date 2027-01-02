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


def test_the_same_place_from_two_terms_is_two_items():
    place = {"cid": "123"}
    assert search_group_places.item_key("a", place) != search_group_places.item_key("b", place)


def test_every_search_group_node_can_be_switched_off():
    from advertcafe_sdk.pipeline_nodes import (search_group_competitors, search_group_deduped_places,
                                               search_group_deduped_search)
    specs = [search_group_places.spec_for("places"), search_group_places.spec_for("search"),
             search_group_competitors.spec_for("places"), search_group_competitors.spec_for("search"),
             search_group_deduped_places.SPEC, search_group_deduped_search.SPEC]
    assert all(spec["has_switch"] is True and not spec.get("asks_first") for spec in specs)  # placed switched on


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


class FakeDedupSdk:
    """Answers Dedup places' and Search group: deduped places' calls, and remembers them."""
    def __init__(self, items, deduped=None):
        self.calls, self.items, self.deduped = [], items, deduped
        self.not_deduped = []  # result ids at the node's own "Not deduped yet"
        self.nodes = self
        self.serper = type("Serper", (), {"lead_places": self, "lead_search": self})()

    def coming_in(self, node_id, limit=25):
        return self.items[:limit]

    def output(self, node_id, output, after=None, limit=100):
        assert output == "not_deduped"
        return {"items": [{"key": f"result:{one}", "data": {"result_id": one}} for one in self.not_deduped[:limit]]}

    def found(self, ids):  # every saved result of each search term asked for (only t1 has any)
        saved = {"t1": [{"page": 1, "position": 1, "result_id": "r-t1a"}, {"page": 1, "position": 2, "result_id": "r-t1b"}]}
        return {term_id: saved[term_id] for term_id in ids if term_id in saved}

    def key(self, ids):
        self.calls.append(("key", sorted(ids)))
        return {"keyed": len(ids), "keys": 3 * len(ids), "not_found": 0}

    def record_items(self, node_id, keys, state, reason=None):
        self.calls.append(("record_items", state, sorted(keys), reason))

    def fill_outputs_with_grouped_serper_results(self, node_id, kind, terms_from, outputs):
        self.calls.append(("grouped", kind, terms_from, outputs))
        return self.deduped


def test_dedup_places_keys_every_result_of_an_items_term_and_records_the_rest_failed():
    from advertcafe_sdk.pipeline_nodes import dedup_places

    sdk = FakeDedupSdk([{"key": "t0:1", "data": {"cid": "1", "result_id": "r1"}},
                        {"key": "t1:2", "data": {"cid": "2", "search_term_id": "t1", "page": 1, "position": 2}},
                        {"key": "t1:5", "data": {"cid": "5"}},          # its term from its key
                        {"key": "t9:3", "data": {"cid": "3", "lead_id": "l1"}}])  # t9 has no saved results
    sdk.deduped = {"grouped": 3, "not_keyed": 0, "results": 3}
    done = dedup_places.tick(sdk, {"id": "n1", "settings": {}})
    # not by page and position: every result of t1, so a place whose rank changed is never left out
    assert ("key", ["r-t1a", "r-t1b", "r1"]) in sdk.calls
    assert ("record_items", "done", ["t0:1", "t1:2", "t1:5"], None) in sdk.calls
    assert ("record_items", "failed", ["t9:3"], "no saved result") in sdk.calls
    assert done == {"keyed": 3, "keys": 9, "no_saved_result": 1, "keyed_late": 0, "places": 3, "not_deduped": 0}
    assert dedup_places.SPEC["inputs"][0]["accepts"] == "item"
    assert "settings" not in dedup_places.SPEC  # it reads its input, never a country setting


def test_dedup_places_by_cid_puts_the_places_of_what_came_in_once_per_cid_at_its_outputs():
    from advertcafe_sdk.pipeline_nodes import dedup_places

    sdk = FakeDedupSdk([], deduped={"grouped": 3483, "not_keyed": 0, "results": 94839})
    done = dedup_places.tick(sdk, {"id": "n1", "settings": {}})
    # its own outputs, so "Deduped places" can be wired into another dedup step; the terms of what came in
    assert ("grouped", "places", "coming_in", {"grouped": "deduped", "not_keyed": "not_deduped"}) in sdk.calls
    assert [one["key"] for one in dedup_places.SPEC["outputs"]] == ["deduped", "not_deduped"]
    assert done == {"keyed": 0, "keys": 0, "no_saved_result": 0, "keyed_late": 0, "places": 3483, "not_deduped": 0}
    # results not keyed yet: it looks again soon
    sdk.deduped = {"grouped": 3480, "not_keyed": 3, "results": 94839}
    assert dedup_places.tick(sdk, {"id": "n1", "settings": {}})["again_in"] == dedup_places.SOON


def test_dedup_places_keys_results_left_at_not_deduped_though_nothing_new_comes_in():
    from advertcafe_sdk.pipeline_nodes import dedup_places

    sdk = FakeDedupSdk([], deduped={"grouped": 2, "not_keyed": 0, "results": 2000})
    sdk.not_deduped = [f"r{number}" for number in range(1500)]
    done = dedup_places.tick(sdk, {"id": "n1", "settings": {}})
    assert done["keyed_late"] == 1000  # one page a run; keyed before the places are worked out again
    assert [call[0] for call in sdk.calls] == ["key", "grouped"]


def test_dedup_search_only_keys_it_has_no_output():
    from advertcafe_sdk.pipeline_nodes import dedup_search

    sdk = FakeDedupSdk([{"key": "t1:2", "data": {"search_term_id": "t1"}}])
    done = dedup_search.tick(sdk, {"id": "n1", "settings": {}})
    assert ("record_items", "done", ["t1:2"], None) in sdk.calls
    assert not [call for call in sdk.calls if call[0] == "grouped"]
    assert done == {"keyed": 2, "keys": 6, "no_saved_result": 0}
    assert dedup_search.SPEC["outputs"] == []


def test_the_deduped_group_looks_again_soon_only_while_results_wait_to_be_keyed():
    from advertcafe_sdk.pipeline_nodes import search_group_deduped_places as deduped

    node = {"id": "n1", "settings": {"country": "croatia", "search_group": "g1"}}
    waiting = FakeDedupSdk([], {"grouped": 10, "not_keyed": 5, "results": 20})
    assert deduped.tick(waiting, node)["again_in"] == deduped.SOON
    assert waiting.calls == [("grouped", "places", {"country": "croatia", "search_group": "g1"}, deduped.OUTPUTS)]
    done = FakeDedupSdk([], {"grouped": 12, "not_keyed": 0, "results": 20})
    assert deduped.tick(done, node)["again_in"] == deduped.LOOK_AGAIN
    nothing = FakeDedupSdk([], None)
    assert deduped.tick(nothing, {"id": "n1", "settings": {}}) == {"skipped": "no country or search group chosen"}
    assert nothing.calls == []


class FakeSearchTable:
    """sdk.serper.lead_search: Dedup search must key the search table, not the places one."""
    def __init__(self, calls):
        self.calls = calls

    def found(self, ids):
        return {"s1": [{"page": 1, "position": 1, "result_id": "sr1"}]} if "s1" in ids else {}

    def key(self, ids):
        self.calls.append(("search key", sorted(ids)))
        return {"keyed": len(ids), "keys": len(ids), "not_found": 0}


def test_dedup_search_keys_the_search_table():
    from advertcafe_sdk.pipeline_nodes import dedup_search

    sdk = FakeDedupSdk([{"key": "s1:a", "data": {"search_term_id": "s1"}}, {"key": "s9:b", "data": {}}])
    sdk.serper.lead_search = FakeSearchTable(sdk.calls)
    done = dedup_search.tick(sdk, {"id": "n1", "settings": {}})
    assert ("search key", ["sr1"]) in sdk.calls and not any(call[0] == "key" for call in sdk.calls)
    assert ("record_items", "done", ["s1:a"], None) in sdk.calls
    assert ("record_items", "failed", ["s9:b"], "no saved result") in sdk.calls
    assert done == {"keyed": 1, "keys": 1, "no_saved_result": 1}
    assert dedup_search.SPEC["inputs"][0]["accepts"] == "item" and dedup_search.SPEC["outputs"] == []


def test_the_deduped_search_looks_again_soon_only_for_results_it_can_still_key():
    from advertcafe_sdk.pipeline_nodes import search_group_deduped_search as node

    sdk = FakeDedupSdk([])
    sdk.fill_outputs_with_grouped_serper_results = lambda node_id, kind, terms_from, outputs: answer
    answer = {"grouped": 4, "not_keyed": 3, "redirects": 3, "results": 9}
    assert node.tick(sdk, {"id": "n", "settings": {"country": "croatia"}})["again_in"] == node.LOOK_AGAIN  # redirects only
    answer = {"grouped": 4, "not_keyed": 3, "redirects": 1, "results": 9}
    assert node.tick(sdk, {"id": "n", "settings": {"country": "croatia"}})["again_in"] == node.SOON
    assert node.tick(sdk, {"id": "n", "settings": {}}) == {"skipped": "no country or search group chosen"}


def test_the_country_node_saves_its_seven_outputs_and_looks_again_soon_only_for_results_it_can_still_key():
    from advertcafe_sdk.pipeline_nodes import country_deduped_results as node

    sdk = FakeDedupSdk([])
    asked = []
    sdk.deduped_country = lambda node_id, outputs: asked.append(outputs) or answer
    answer = {"website": 4, "not_deduped": 3, "redirects": 3}
    assert node.tick(sdk, {"id": "n", "settings": {"country": "croatia"}})["again_in"] == node.LOOK_AGAIN  # redirects only
    answer = {"website": 4, "not_deduped": 3, "redirects": 1}
    assert node.tick(sdk, {"id": "n", "settings": {"country": "croatia"}})["again_in"] == node.SOON
    assert node.tick(sdk, {"id": "n", "settings": {}}) == {"skipped": "no country chosen"}
    assert set(asked[0]) == {output["key"] for output in node.SPEC["outputs"]}
    assert node.SPEC["inputs"] == []


class FakeSocialSdk:
    """Answers Social page's and the breakdowns' calls, and remembers what they put where."""
    def __init__(self, items):
        self.items, self.added = items, {}
        self.nodes, self.links = self, self

    def coming_in(self, node_id, limit=25):
        return self.items[:limit]

    def add_items(self, node_id, output, items, moves=False):
        self.added.setdefault(output, []).extend(items)

    def kinds(self):  # only what this test needs: tiktok.com is "tiktok"
        return {"rules": [{"kind": "tiktok", "host_regex": r"(^|\.)tiktok\.com$"}]}

    def social_pages(self, links):  # as core's rule answers these links (checked on local advert.cafe, 2026-12-24)
        known = {"https://www.facebook.com/avaxrentacar/": {"page": "facebook.com/avaxrentacar", "is_page": True},
                 "https://www.facebook.com/NovasolGlobal/posts/1": {"page": "facebook.com/novasolglobal", "is_page": False},
                 "https://www.facebook.com/photo.php?fbid=1": {"page": None, "is_page": False},
                 "https://www.instagram.com/split.cars/": {"page": "instagram.com/split.cars", "is_page": True},
                 "https://www.instagram.com/split.cars/reels/": {"page": "instagram.com/split.cars", "is_page": False},
                 "https://www.instagram.com/p/C1a/": {"page": None, "is_page": False}}
        return {link: known[link] for link in links}


def test_social_page_sorts_each_link_by_its_platform_and_changes_nothing():
    from advertcafe_sdk.pipeline_nodes import social_page

    sdk = FakeSocialSdk([{"key": "a", "data": {"link": "https://facebook.com/avax", "link_kind": "facebook"}},
                         {"key": "b", "data": {"link": "https://instagram.com/split.cars", "link_kind": "instagram"}},
                         {"key": "c", "data": {"link": "https://linktr.ee/split", "link_kind": "linktree"}},
                         {"key": "d", "data": {"link": "https://www.tiktok.com/@splitcars"}}])  # no link_kind: read again
    done = social_page.tick(sdk, {"id": "n1", "settings": {}})
    assert {output: [one["key"] for one in items] for output, items in sdk.added.items()} == {
        "facebook": ["a"], "instagram": ["b"], "other": ["c"], "tiktok": ["d"]}
    assert sdk.added["facebook"][0]["data"] == {"link": "https://facebook.com/avax", "link_kind": "facebook"}
    assert done["sorted"] == 4
    assert {one["key"] for one in social_page.SPEC["outputs"]} == {*social_page.PLATFORMS, "other"}
    assert social_page.SPEC["inputs"][0]["holds_only_what_comes_in"] is True


def test_the_facebook_and_instagram_breakdowns_split_pages_from_posts():
    from advertcafe_sdk.pipeline_nodes import social_breakdown

    facebook = FakeSocialSdk([{"key": "a", "data": {"link": "https://www.facebook.com/avaxrentacar/"}},
                              {"key": "b", "data": {"link": "https://www.facebook.com/NovasolGlobal/posts/1"}},
                              {"key": "c", "data": {"link": "https://www.facebook.com/photo.php?fbid=1"}}])
    social_breakdown.FACEBOOK.tick(facebook, {"id": "n1", "settings": {}})
    assert {output: [one["key"] for one in items] for output, items in facebook.added.items()} == {
        "page": ["a"], "on_page": ["b"], "no_page": ["c"]}
    assert facebook.added["on_page"][0]["data"]["social_page"] == "facebook.com/novasolglobal"

    instagram = FakeSocialSdk([{"key": "a", "data": {"link": "https://www.instagram.com/split.cars/"}},
                               {"key": "b", "data": {"link": "https://www.instagram.com/split.cars/reels/"}},
                               {"key": "c", "data": {"link": "https://www.instagram.com/p/C1a/"}}])
    social_breakdown.INSTAGRAM.tick(instagram, {"id": "n2", "settings": {}})
    assert {output: [one["key"] for one in items] for output, items in instagram.added.items()} == {
        "page": ["a"], "on_page": ["b"], "no_page": ["c"]}
    assert [one["label"] for one in social_breakdown.INSTAGRAM_SPEC["outputs"]] == [
        "Profile", "On a profile", "Post or reel, no profile"]
    assert social_breakdown.FACEBOOK_SPEC["key"] != social_breakdown.INSTAGRAM_SPEC["key"]


def test_snippet_score_has_advertcafe_do_the_run_and_looks_again_while_answers_are_on_the_way():
    from advertcafe_sdk.pipeline_nodes import snippet_score

    class Sdk:
        def __init__(self, answer):
            self.answer, self.asked = answer, []
            self.nodes = self

        def snippet_scores(self, node_id, outputs, most):
            self.asked.append((node_id, outputs, most))
            return dict(self.answer)

    sdk = Sdk({"scored": 0, "sent": 1000, "on_the_way": 1000})
    assert snippet_score.tick(sdk, {"id": "n1", "settings": {}})["again_in"] == snippet_score.SOON
    assert sdk.asked == [("n1", {"scored": "scored", "failed_to_score": "failed_to_score"}, 1000)]
    # nothing on the way and nothing waits: the heartbeat
    assert "again_in" not in snippet_score.tick(Sdk({"scored": 0, "sent": 0, "on_the_way": 0}), {"id": "n1"})
    # switched off somewhere: says why, does not hurry
    off = snippet_score.tick(Sdk({"not_sent": "no key for the AI service (AISERVICE_API_KEY)"}), {"id": "n1"})
    assert off == {"not_sent": "no key for the AI service (AISERVICE_API_KEY)"}
    spec = snippet_score.SPEC
    assert spec["asks_first"] is True  # costs AI: placed off
    assert spec["inputs"][0]["counts_what_it_recorded"] and spec["inputs"][0]["holds_only_what_comes_in"]
    assert [one["key"] for one in spec["outputs"]] == list(snippet_score.OUTPUTS)


def test_scrape_homepage_has_advertcafe_ask_the_crawler_and_makes_no_call_of_its_own():
    """Input only, off until switched on, and the crawler (crawlfast or the crawl service) is a setting core reads: the
    node only calls sdk.leads.ask_for_homepages and sdk.nodes.record_leads (owner, 2026-12-26: "node needs to be http
    independent"; 2026-12-28: core knows no node)."""
    import inspect

    from advertcafe_sdk.pipeline_nodes import scrape_homepage

    class Sdk:
        def __init__(self, lead_count):
            self.lead_ids = [f"l{number}" for number in range(lead_count)]
            self.asked, self.records = [], []
            self.nodes = self.leads = self

        def coming_in(self, node_id, limit):
            return [{"id": lead_id} for lead_id in self.lead_ids[:limit]]

        def ask_for_homepages(self, lead_ids, crawler):
            self.asked.append((tuple(lead_ids), crawler))
            # l0 asked before, l1 has no website, l2 not found at all
            outcomes = {lead_id: {"asked": True, "reason": None} for lead_id in lead_ids if lead_id != "l2"}
            outcomes["l0"] = {"asked": True, "reason": "already asked"}
            outcomes["l1"] = {"asked": False, "reason": "no website"}
            return outcomes

        def record_leads(self, node_id, records):
            self.records.extend(records)
            return {"recorded": len(records)}

    sdk = Sdk(scrape_homepage.PER_RUN)
    done = scrape_homepage.tick(sdk, {"id": "n1", "enabled": True, "settings": {"crawler": "crawl_service"}})
    assert done["again_in"] == scrape_homepage.SOON and done["crawler"] == "crawl_service"
    assert done["already_asked"] == 1 and done["failed"] == 2 and done["asked"] == scrape_homepage.PER_RUN - 3
    assert {record["lead_id"] for record in sdk.records} == set(sdk.lead_ids)  # every lead taken is recorded
    assert {"lead_id": "l2", "state": "failed", "reason": "no such lead"} in sdk.records
    # fewer than a run waited: once a minute; switched off: nothing asked
    assert scrape_homepage.tick(Sdk(3), {"id": "n1", "enabled": True, "settings": {}})["again_in"] == \
        scrape_homepage.EVERY_MINUTE
    off = Sdk(3)
    assert "not_asked" in scrape_homepage.tick(off, {"id": "n1", "enabled": False, "settings": {}}) and not off.asked
    spec = scrape_homepage.SPEC
    assert spec["asks_first"] is True and spec["outputs"] == []
    assert [one["value"] for one in spec["settings"][0]["options"]] == ["crawlfast", "crawl_service"]
    source = inspect.getsource(scrape_homepage)
    assert not any(word in source for word in ("requests", "httpx", "urllib", "http://", "https://"))


def test_every_node_says_on_which_pipelines_it_is_offered(monkeypatch):
    from advertcafe_sdk.pipeline_nodes import worker

    monkeypatch.setenv("SERPER_SERVICE_API_KEY", "test")
    monkeypatch.setenv("CRAWL_SERVICE_API_KEY", "test")
    without_scope = [node.key for node in worker.nodes("http://core.test") if not node.spec.get("scope")]
    assert without_scope == []
