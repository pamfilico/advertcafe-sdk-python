"""Serper: places' tick and the search group's pacing, against fakes: no advert.cafe, no Serper service.
Test list: test_pipeline_nodes-todo.md (done).

    story                                                         checked
    ------------------------------------------------------------  ---------------------------------------------------
    1. it sends only what came in, one service key per term       batches.create items keyed work_key(term)
    2. a key the service already has is not a failure             refused "already_submitted" -> "sent"
    3. a term with no country code fails without being sent       "failed", never in a batch
    4. collect: done -> results saved, "done"; failed or          serper.lead_places.save + record "done"; "failed"
       unknown at the service -> "failed"
    5. a term still at the service stays "sent"                    nothing recorded, again_in while waiting
    6. the search group looks again soon while busy, rarely       again_in SOON / LOOK_AGAIN
       when nothing is out and nothing is left to give
"""
from __future__ import annotations

import pytest

pytest.importorskip("serper_sdk", reason="the [nodes] extra (needs Python 3.11+)")
pytest.importorskip("pamfilico_jobs", reason="the [nodes] extra")

from serper_sdk import SerperServiceError  # noqa: E402

from advertcafe_sdk.pipeline_nodes import search_group_places, serper_places

NODE = {"id": "n1", "enabled": True, "settings": {}}


class FakeSdk:
    """advert.cafe as the Serper node sees it: terms coming in, its records, saved results."""
    client_id = "client-42"

    def __init__(self, coming_in=(), sent=()):
        self.nodes = self.search_terms = self
        self._coming_in = list(coming_in)
        self.records = {"sent": list(sent), "done": [], "failed": []}
        self.saved = {}

    def coming_in(self, node_id, limit):
        return self._coming_in[:limit]

    def terms(self, node_id, state):
        return {"ids": list(self.records[state])}

    def record_terms(self, node_id, ids, state):
        for term_id in ids:
            for kept in self.records.values():
                if term_id in kept:
                    kept.remove(term_id)
            self.records[state].append(term_id)

    @property
    def serper(self):
        return FakeSerperResults(self)


class FakeSerperResults:
    """sdk.serper: lead_places / lead_search, each saving into the fake's ``saved`` with its kind."""
    def __init__(self, sdk):
        self.lead_places, self.lead_search = FakeTable(sdk, "places"), FakeTable(sdk, "search")


class FakeTable:
    def __init__(self, sdk, kind):
        self.sdk, self.kind = sdk, kind

    def save(self, term_id, results):
        self.sdk.saved[term_id] = (self.kind, results)


class FakeSerper:
    """The Serper service: works by key, and batches it accepts or refuses."""
    def __init__(self, works=None, refuse=None):
        self.works, self.batches = self, self
        self._works = works or {}
        self._refuse = refuse or {}
        self.sent = []

    def by_key(self, key):
        return self._works.get(key)

    def create(self, kind, items, user_id, callback_url):
        self.sent.append((kind, [item["key"] for item in items]))
        refused = [{"key": key, "reason": reason} for key, reason in self._refuse.items()]
        if refused:
            raise SerperServiceError("refused", status=409, detail={"refused": refused})
        return {"accepted": len(items)}


def term(term_id, gl="hr"):
    return {"id": term_id, "query_sent": f"car rental {term_id}", "gl": gl, "with": {"pages": "1"}}


def tick(sdk, serper):
    return serper_places.tick(sdk, serper, NODE, "http://core.test/api/v1/webhooks/serper")


def test_it_sends_only_what_came_in_one_key_per_term():
    sdk, serper = FakeSdk(coming_in=[term("a"), term("b")]), FakeSerper()
    tick(sdk, serper)
    assert serper.sent == [("places", ["ext-term-a:places", "ext-term-b:places"])]
    assert sdk.records["sent"] == ["a", "b"]


def test_a_key_the_service_already_has_is_not_a_failure():
    sdk = FakeSdk(coming_in=[term("a"), term("b")])
    serper = FakeSerper(refuse={"ext-term-a:places": "already_submitted", "ext-term-b:places": "bad_input"})
    tick(sdk, serper)
    assert sdk.records["sent"] == ["a"] and sdk.records["failed"] == ["b"]


def test_a_term_with_no_country_fails_without_being_sent():
    sdk, serper = FakeSdk(coming_in=[term("a", gl=None)]), FakeSerper()
    tick(sdk, serper)
    assert serper.sent == [] and sdk.records["failed"] == ["a"]


def test_collect_saves_done_and_records_failed_and_unknown():
    works = {"ext-term-a:places": {"state": "done", "result": {"results": [{"cid": "1"}, {"cid": "2"}]}},
             "ext-term-b:places": {"state": "failed"}}  # c: unknown at the service
    sdk, serper = FakeSdk(sent=["a", "b", "c"]), FakeSerper(works=works)
    answer = tick(sdk, serper)
    assert sdk.saved == {"a": ("places", [{"cid": "1"}, {"cid": "2"}])}
    assert sdk.records["done"] == ["a"] and sorted(sdk.records["failed"]) == ["b", "c"]
    assert answer["collected"] == {"done": 1, "failed": 2, "waiting": 0, "results": 2}


def test_a_term_still_at_the_service_stays_sent_and_it_looks_again():
    sdk, serper = FakeSdk(sent=["a"]), FakeSerper(works={"ext-term-a:places": {"state": "running"}})
    answer = tick(sdk, serper)
    assert sdk.records["sent"] == ["a"] and answer["again_in"] == serper_places.SOON


def test_the_search_group_looks_again_soon_while_busy_rarely_when_idle():
    class Split:
        def __init__(self, now, more):
            self.nodes = self.search_terms = self
            self.answer = {"now": now, "new": 0, "remaining": 0, "completed": 0,
                           "to_give": {"handed": [], "before": []}, "more_to_give": more}

        def search_group_batch(self, node_id, **asked):
            return self.answer

    busy = search_group_places.tick(Split(now=25, more=False), {"id": "n1", "settings": {}})
    idle = search_group_places.tick(Split(now=0, more=False), {"id": "n1", "settings": {}})
    giving = search_group_places.tick(Split(now=0, more=True), {"id": "n1", "settings": {}})
    assert busy["again_in"] == giving["again_in"] == search_group_places.SOON
    assert idle["again_in"] == search_group_places.LOOK_AGAIN


def test_the_search_group_gives_what_was_found_and_records_placed_and_reused():
    class Giving:
        def __init__(self):
            self.nodes = self.search_terms = self
            self.added, self.recorded = [], {}

        def found(self, ids, kind):
            return {"h1": {"places": [{"cid": "9", "title": "Split Cars"}]},
                    "b1": {"places": [{"cid": "9", "title": "Split Cars"}, {"cid": "7"}]}}

        def add_items(self, node_id, output, items):
            self.added.append((output, [item["key"] for item in items]))

        def record_terms(self, node_id, ids, state):
            self.recorded[state] = ids

    sdk = Giving()
    counts = search_group_places.give_places(sdk, {"id": "n1"}, handed=["h1"], before=["b1"])
    assert sdk.added == [("places", ["h1:9", "b1:9", "b1:7"])]  # the same place from two terms is two items
    assert sdk.recorded == {"placed": ["h1"], "reused": ["b1"]}
    assert counts == {"terms": 2, "places": 3}
