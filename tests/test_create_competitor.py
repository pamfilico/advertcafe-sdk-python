"""The competitor nodes: what each run asks advert.cafe for, and where each competitor goes."""
from advertcafe_sdk.pipeline_nodes import competitor_steps, create_competitor, mark_competitors, saved_competitors

ON = {"id": "n1", "enabled": True, "settings": {}}


class FakeSdk:
    def __init__(self, waiting=(), sent=(), states=None, scores=None, placed=None):
        self.waiting, self.sent = list(waiting), list(sent)
        self.states, self.found, self.placed = states or {}, scores or {}, placed or {}
        self.asked, self.at_output, self.recorded, self.marked = [], {}, [], []
        self.moved_keys, self.filled, self.found_placed, self.data = [], [], [], {}
        self.nodes = self.competitors = self
        self.serper = type("Serper", (), {"competitors_from_results": self})()

    def coming_in(self, node_id, limit):
        return [{"key": key} for key in self.waiting[:limit]]

    def recorded_items(self, node_id, state):
        return {"items": [{"key": key} for key in self.sent]}

    def make(self, results, status):
        self.asked.append(status)
        return {"competitors": {"a": "c1", "b": "c1"}, "rows": {"c1": {"title": "One"}}, "made": 1, "reused": 0,
                "refused": {"f": "not its own"}}

    def set_items(self, node_id, output, items):
        self.add_items(node_id, output, items)

    def add_items(self, node_id, output, items, moves=False):
        self.at_output.setdefault(output, []).extend(item["key"] for item in items)
        self.data.update({item["key"]: item["data"] for item in items})

    def record_items(self, node_id, keys, state, reason=None):
        self.recorded.append((state, keys, reason))

    def run_step(self, step, keys, retry_failed):
        self.asked.append((step, keys, retry_failed))
        return {"states": {key: self.states[key] for key in keys}, "items": {}, "started": 1}

    def moved(self, step, node_id):
        return self.moved_keys

    def fill_answers(self, node_id, output, of_output):
        self.filled.append((output, of_output))
        return {"items": 1}

    def place_found(self, node_id, what, keys, outputs):
        self.found_placed.append((what, keys, list(outputs)))
        return {output: len(keys) for output in outputs}

    def read_all(self, node_id, output):
        return [{"key": key} for key in self.placed.get(output, [])]

    def scores(self, keys):
        return {key: {"data": {}, **self.found[key]} for key in keys}

    def mark(self, keys, status):
        self.marked.append((status, keys))

    def saved(self):
        yield from ({"key": f"c{number}", "data": {}} for number in range(700))


def test_two_pages_of_one_website_are_one_competitor_and_every_result_is_recorded():
    sdk = FakeSdk(["a", "b", "f"])
    assert create_competitor.tick(sdk, ON) == {"made": 1, "reused": 0, "failed": 1, "waited": 3, "again_in": 60}
    assert sdk.asked == ["candidate"] and sdk.at_output == {"competitors": ["c1"]}
    assert sdk.recorded == [("done", ["a", "b"], None), ("failed", ["f"], "not its own")]


def test_switched_off_nothing_is_asked():
    for node in (create_competitor, competitor_steps.PRICING, mark_competitors):
        sdk = FakeSdk(["a"])
        assert node.tick(sdk, {**ON, "enabled": False})["again_in"] == 60
        assert sdk.asked == [] and sdk.recorded == [] and sdk.at_output == {}


def test_a_step_starts_the_new_ones_and_places_the_finished():
    sdk = FakeSdk(["new", "known"], ["paid", "free", "broken", "slow"], states={
        "new": {"state": "asked"}, "known": {"state": "done"}, "paid": {"state": "done"}, "free": {"state": "none"},
        "broken": {"state": "failed", "reason": "No page"}, "slow": {"state": "asked"}})
    ran = competitor_steps.PRICING.tick(sdk, ON)
    assert sdk.asked == [("pricing", ["new", "known"], True), ("pricing", ["paid", "free", "broken", "slow"], False)]
    assert sdk.at_output == {"done": ["known", "paid"], "none": ["free"], "failed": ["broken"]}
    assert ("sent", ["new"], None) in sdk.recorded and ("failed", ["broken"], "No page") in sdk.recorded
    assert (ran["on_the_way"], ran["again_in"]) == (2, 30)
    assert not [one for one in sdk.recorded if one[0] == "sent" and "slow" in one[1]]


def test_the_score_marks_it_unless_a_person_did():
    sdk = FakeSdk(["high", "mid", "low", "persons"], placed={"candidate": ["moved"]}, scores={
        "high": {"homepage_score": 0.9, "status": "candidate", "status_set_by": None},
        "mid": {"homepage_score": 0.5, "status": "candidate", "status_set_by": None},
        "low": {"homepage_score": 0.05, "status": "candidate", "status_set_by": None},
        "persons": {"homepage_score": 0.05, "status": "qualified", "status_set_by": "person"},
        "moved": {"homepage_score": 0.5, "status": "rejected", "status_set_by": "person"}})
    mark_competitors.tick(sdk, ON)
    assert sdk.marked == [("qualified", ["high"]), ("rejected", ["low"])]
    assert sdk.at_output == {"qualified": ["high", "persons"], "candidate": ["mid"], "rejected": ["low", "moved"]}


def test_every_saved_competitor_goes_out():
    sdk = FakeSdk()
    assert saved_competitors.tick(sdk, ON)["competitors"] == 700
    assert len(sdk.at_output["competitors"]) == 700


def test_each_step_is_one_node_of_competitor_pipelines_only():
    specs = [node.spec for node in competitor_steps.NODES]
    assert len({spec["key"] for spec in specs}) == 21
    assert all(spec["scope"] == ["competitors"] and spec["asks_first"] for spec in specs)


def test_what_was_read_goes_out_as_its_own_kind():
    kinds = {node.spec["key"]: [one["carries"] for one in node.spec["outputs"] if one.get("overlaps")]
             for node in competitor_steps.NODES}
    assert kinds["ext:competitor_pricing"] == ["pricing"] and kinds["ext:competitor_features"] == ["features"]
    assert kinds["ext:competitor_homepage_metadata"] == kinds["ext:competitor_website_metadata"] == ["metadata"]
    assert kinds["ext:competitor_scrape_website"] == [] and kinds["ext:competitor_homepage_score"] == []
    sdk = FakeSdk()
    competitor_steps.PRICING.tick(sdk, ON)
    competitor_steps.SITE.tick(sdk, ON)
    assert sdk.filled == [("pricing", "done")]


def test_one_read_again_elsewhere_moves_to_where_it_belongs_now():
    sdk = FakeSdk(states={"gone": {"state": "none"}})
    sdk.moved_keys = ["gone"]
    competitor_steps.PRICING.tick(sdk, ON)
    assert sdk.at_output == {"none": ["gone"]} and ("done", ["gone"], None) in sdk.recorded


def test_what_the_small_models_are_not_sure_of_goes_out_for_the_strong_one():
    outputs = [one["key"] for one in competitor_steps.PRICE_CHECK.spec["outputs"]]
    assert outputs == ["done", "none", "doubt", "failed", "pricing"]
    sdk = FakeSdk(["sure", "unsure"], states={"sure": {"state": "done"}, "unsure": {"state": "doubt"}})
    ran = competitor_steps.PRICE_CHECK.tick(sdk, ON)
    assert sdk.at_output == {"done": ["sure"], "doubt": ["unsure"]} and ran["on_the_way"] == 0
    assert sorted(key for state, keys, _ in sdk.recorded if state == "done" for key in keys) == ["sure", "unsure"]


def test_the_links_of_a_sitemap_are_placed_before_their_competitor():
    sdk = FakeSdk(["read", "slow"], ["gone"], states={
        "read": {"state": "done", "count": 3, "crawled": 1, "not_crawled": 2}, "slow": {"state": "asked"},
        "gone": {"state": "failed", "reason": "Its sitemaps were not read yet."}})
    ran = competitor_steps.SITEMAP_LINKS.tick(sdk, ON)
    assert sdk.found_placed == [("sitemap_links", ["read"], ["crawled", "not_crawled"]), ("sitemap_links", ["gone"], ["crawled", "not_crawled"])]
    assert sdk.at_output == {"done": ["read"], "failed": ["gone"]} and ran["on_the_way"] == 1
    assert sdk.data["read"]["not_crawled"] == 2


def test_sitemaps_and_links_are_kinds_of_their_own():
    carries = {one["key"]: one["carries"] for node in (competitor_steps.SITEMAPS, competitor_steps.SITEMAP_LINKS)
               for one in node.spec["outputs"] if one.get("overlaps")}
    assert carries == {"sitemaps": "sitemap", "crawled": "link", "not_crawled": "link"}
