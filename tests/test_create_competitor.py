"""The competitor nodes: what each run asks advert.cafe for, and where each competitor goes."""
from advertcafe_sdk.pipeline_nodes import competitor_steps, create_competitor, mark_competitors, saved_competitors

ON = {"id": "n1", "enabled": True, "settings": {}}


class FakeSdk:
    def __init__(self, waiting=(), sent=(), states=None, scores=None, placed=None):
        self.waiting, self.sent = list(waiting), list(sent)
        self.states, self.found, self.placed = states or {}, scores or {}, placed or {}
        self.asked, self.at_output, self.recorded, self.marked = [], {}, [], []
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

    def record_items(self, node_id, keys, state, reason=None):
        self.recorded.append((state, keys, reason))

    def run_step(self, step, keys, retry_failed):
        self.asked.append((step, keys, retry_failed))
        return {"states": {key: self.states[key] for key in keys}, "items": {}, "started": 1}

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
    assert len({spec["key"] for spec in specs}) == 12
    assert all(spec["scope"] == ["competitors"] and spec["asks_first"] for spec in specs)
