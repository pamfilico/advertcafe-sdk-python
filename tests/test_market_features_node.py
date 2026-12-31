"""The market table's nodes: each competitor goes where advert.cafe says it stands, and nothing runs switched off."""
from advertcafe_sdk.pipeline_nodes import market_features


class FakeNodes:
    def __init__(self, coming=(), sent=()):
        self.coming, self.sent, self.added, self.records = list(coming), list(sent), {}, []

    def coming_in(self, node_id, limit):
        return [{"key": key, "data": {"features": {"count": 3}}} for key in self.coming]

    def recorded_items(self, node_id, state):
        return {"items": [{"key": key} for key in self.sent]}

    def add_items(self, node_id, output, items, moves):
        self.added.setdefault(output, []).extend(item["key"] for item in items)

    def record_items(self, node_id, keys, state, reason=None):
        self.records.append((state, sorted(keys)))


class FakeCompetitors:
    def __init__(self, states, answer):
        self.states, self.answer, self.asked = states, answer, []

    def advance_market_stage(self, stage, competitor_ids):
        self.asked.append((stage, sorted(competitor_ids)))
        return {"states": {key: self.states[key] for key in competitor_ids}, **self.answer}


class FakeSdk:
    def __init__(self, nodes, states, **answer):
        self.nodes, self.competitors = nodes, FakeCompetitors(states, {"left": 0, **answer})


ON = {"id": "n1", "enabled": True, "settings": {}}
COLLECT, ROWS, PLACE, MISSING, OURS, KANO = market_features.NODES


def test_each_competitor_goes_where_it_stands_and_the_waiting_ones_are_asked_again():
    nodes = FakeNodes(coming=["a", "b", "c"], sent=["d"])
    sdk = FakeSdk(nodes, {"a": "done", "b": "none", "c": "waiting", "d": "done"}, left=40)
    answer = COLLECT.tick(sdk, ON)
    assert sdk.competitors.asked == [("collect", ["a", "b", "c", "d"])]
    assert nodes.added == {"done": ["a", "d"], "none": ["b"]}
    assert ("sent", ["c"]) in nodes.records
    assert answer["on_the_way"] == 1 and answer["again_in"] == market_features.WHILE_WORKING


def test_a_run_goes_on_when_nothing_came_in_so_a_newly_qualified_competitor_is_picked_up():
    sdk = FakeSdk(FakeNodes(), {})
    assert PLACE.tick(sdk, ON)["again_in"] == market_features.EVERY_HOUR
    assert sdk.competitors.asked == [("place", [])]


def test_waiting_for_an_earlier_stage_looks_again_soon():
    sdk = FakeSdk(FakeNodes(coming=["a"]), {"a": "waiting"}, not_run="waits for rows")
    assert KANO.tick(sdk, ON)["again_in"] == market_features.WHILE_WAITING


def test_off_runs_nothing_and_a_node_with_one_output_loses_nobody():
    sdk = FakeSdk(FakeNodes(coming=["a"]), {"a": "none"})
    assert OURS.tick(sdk, {**ON, "enabled": False})["not_run"] == "switched off"
    assert sdk.competitors.asked == []
    ROWS.tick(sdk, ON)
    assert sdk.nodes.added == {"done": ["a"]}
