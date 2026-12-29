"""Resolve Google redirects: every item gets the answer of its own place, and none waits forever."""
from types import SimpleNamespace

from advertcafe_sdk.pipeline_nodes import resolve_redirects as node

GOOGLE = "https://google.com/goto?url="


class FakeSdk:
    client_id = "client-42"

    def __init__(self, items, saved=None):
        self.items, self.saved = {one["key"]: one for one in items}, saved or {}
        self.records, self.calls = {}, []
        self.nodes = self
        self.serper = SimpleNamespace(lead_places=self, lead_search=self)

    def coming_in(self, node_id, limit=25):
        return [one for key, one in self.items.items() if key not in self.records][:limit]

    def record_items(self, node_id, keys, state, reason=None):
        self.records.update({key: (state, reason) for key in keys})

    def recorded_items(self, node_id, state="sent"):
        return {"items": [{"key": key, "reason": why} for key, (one, why) in self.records.items() if one == state]}

    def forget_items(self, node_id, state, reason=None):
        self.records = {key: one for key, one in self.records.items() if one != (state, reason)}

    def found(self, terms):
        return {term: self.saved[term] for term in terms if term in self.saved}

    def replace_links(self, links):
        assert len({one["result_id"] for one in links}) == len(links), "core keeps one answer per result and call"
        self.calls.append(links)
        return {"replaced": sum("link" in one for one in links), "failed": sum("failed" in one for one in links)}


class FakeCrawl:
    """Keeps one work per key, as the crawl service does."""

    def __init__(self):
        self.kept, self.batches = {}, 0

    def send(self, user_id, items):
        assert len({one["key"] for one in items}) == len(items)
        refused = [{"key": one["key"], "reason": "already_submitted", "work_id": one["key"],
                    "state": self.kept[one["key"]]["state"]} for one in items if one["key"] in self.kept]
        new = [one for one in items if one["key"] not in self.kept]
        self.batches += bool(new)
        for one in new:
            self.kept[one["key"]] = {**one, "state": "queued", "batch": f"b{self.batches}"}
        return {"batch_id": f"b{self.batches}" if new else None, "refused": refused}

    def works(self, batch_id):
        return [one for one in self.kept.values() if one["batch"] == batch_id]

    def work(self, work_id):
        return self.kept[work_id]

    def finish(self):
        for one in self.kept.values():
            one.update(state="done", result={"resolved": one["input"]["url"].removeprefix(GOOGLE)})


def place(term, cid, site, position=1, **more):
    return {"key": f"{term}:{cid}", "data": {"search_term_id": term, "cid": cid, "link": GOOGLE + site, "page": 1,
                                              "position": position, "source": "places", **more}}


def test_a_place_whose_rank_changed_is_matched_by_its_cid_not_its_position():
    sdk = FakeSdk([place("t1", "111", "https://a.example", position=1), place("t1", "222", "https://b.example", position=1)],
                  {"t1": [{"result_id": "r-b", "cid": "222", "page": 1, "position": 1},
                          {"result_id": "r-a", "cid": 111, "page": 1, "position": 2}]})
    crawl = FakeCrawl()
    assert node.tick(sdk, crawl, {"id": "n"})["sent"] == 2
    crawl.finish()
    assert node.tick(sdk, crawl, {"id": "n"})["replaced"] == 2
    assert {one["result_id"]: one["link"] for call in sdk.calls for one in call} == {
        "r-a": "https://a.example", "r-b": "https://b.example"}
    assert set(sdk.records.values()) == {("done", None)}


def test_a_place_that_is_not_among_the_saved_results_fails_instead_of_taking_anothers():
    sdk = FakeSdk([place("t1", "111", "https://a.example")],
                  {"t1": [{"result_id": "r-b", "cid": "222", "page": 1, "position": 1}]})
    node.tick(sdk, FakeCrawl(), {"id": "n"})
    assert sdk.records == {"t1:111": ("failed", "no_raw_result")}


def test_two_items_of_one_result_are_one_work_and_both_get_the_answer():
    sdk = FakeSdk([place("t1", "111", "https://a.example", result_id="r-a"),
                   {**place("t1", "111", "https://a.example", result_id="r-a"), "key": "cid:111"}])
    crawl = FakeCrawl()
    assert node.tick(sdk, crawl, {"id": "n"})["sent"] == 2 and len(crawl.kept) == 1
    crawl.finish()
    assert node.tick(sdk, crawl, {"id": "n"})["still_sent"] == 0
    assert sdk.records == {"t1:111": ("done", None), "cid:111": ("done", None)}


def lost_item():
    """An item recorded "sent" in a batch whose only work names another item, as the node did before."""
    sdk = FakeSdk([place("t1", "111", "https://a.example", result_id="r-a")])
    sdk.records = {"t1:111": ("sent", "b1")}
    crawl = FakeCrawl()
    crawl.send("client-42", [{"key": "lead-places:r-a", "input": {"url": GOOGLE + "https://a.example"},
                              "metadata": {"item_key": "t2:111", "result_id": "r-a"}}])
    return sdk, crawl


def test_an_item_its_finished_batch_never_named_comes_in_again_and_is_answered():
    sdk, crawl = lost_item()
    crawl.finish()
    report = node.tick(sdk, crawl, {"id": "n"})
    assert (report["sent_again"], report["still_sent"]) == (1, 0)
    assert sdk.records == {"t1:111": ("done", None)}


def test_a_batch_still_in_work_keeps_its_items():
    sdk, crawl = lost_item()
    assert node.tick(sdk, crawl, {"id": "n"})["still_sent"] == 1
    assert sdk.records == {"t1:111": ("sent", "b1")}
