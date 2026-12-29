"""Search group: places (SDK) decides its batches itself; advert.cafe only finds terms and fills outputs by filter.
The rules moved from core's old search_group_batch (2026-12-28): one batch at a time, the next only when it is done, a
term the next node gave up on leaves the batch and waits in "remaining", a term counted once, no whole group's ids in
any call."""

from advertcafe_sdk.pipeline_nodes import search_group_places


class FakeCore:
    """advert.cafe as the node sees it: the group's terms in run order, which are searched, the node's records and
    outputs, and the terms the next node recorded "failed". Remembers the size of every call."""

    def __init__(self, terms: int, searched=()):
        self.nodes = self.search_terms = self
        self.order = [f"t{n:03}" for n in range(terms)]
        self.searched = set(searched)
        self.records, self.outputs, self.failed = {}, {}, set()
        self.biggest_call = 0

    def _ids_in(self, state):
        return [t for t in self.order if (t in self.searched) == (state == "completed")]

    def find(self, state, kind="places", country=None, search_group=None, limit=25, ids=None, not_recorded=None):
        found = [t for t in self._ids_in(state) if ids is None or t in ids]
        if not_recorded:
            found = [t for t in found if self.records.get(t) not in not_recorded["states"]]
        self.biggest_call = max(self.biggest_call, len(ids or []), min(len(found), limit))
        return {"ids": found[:limit], "more": len(found) > limit}

    def read_all(self, node_id, output):
        return [{"key": t} for t in self.outputs.get(output, [])]

    def fed_terms(self, node_id, output, state="failed"):
        return [t for t in self.outputs.get(output, []) if t in self.failed]

    def record_terms(self, node_id, ids, state):
        self.records.update({t: state for t in ids})

    def replace_terms(self, node_id, output, ids):
        self.biggest_call = max(self.biggest_call, len(ids))
        self.outputs[output] = list(ids)

    def fill_terms(self, node_id, output, term_filter, except_outputs=None):
        left_out = {t for other in except_outputs or [] for t in self.outputs.get(other, [])}
        self.outputs[output] = [t for t in self._ids_in(term_filter["state"]) if t not in left_out]
        return {"count": len(self.outputs[output]), "changed": True}

    def found(self, ids, kind):
        return {t: {"places": [{"cid": f"c-{t}"}]} for t in ids}

    def add_items(self, node_id, output, items):
        self.outputs.setdefault(output, []).extend(item["key"] for item in items)


NODE = {"id": "n1", "settings": {"per_run": "5", "country": "croatia"}}


def run(core):
    return search_group_places.tick(core, NODE)


def test_one_batch_at_a_time_the_next_only_when_it_is_done():
    core = FakeCore(terms=12)
    first = run(core)
    assert core.outputs["to_run"] == ["t000", "t001", "t002", "t003", "t004"] and first["new"] == 5
    core.searched |= {"t000", "t001"}
    second = run(core)
    assert core.outputs["to_run"] == ["t000", "t001", "t002", "t003", "t004"] and second["new"] == 0
    core.searched |= {"t002", "t003", "t004"}
    run(core)
    assert core.outputs["to_run"] == ["t005", "t006", "t007", "t008", "t009"]


def test_a_term_counted_once_and_the_three_add_up_to_the_group():
    core = FakeCore(terms=12, searched={"t010", "t011"})
    done = run(core)
    assert done["batch"] + done["remaining"] + done["completed"] == 12
    assert not set(core.outputs["to_run"]) & set(core.outputs["remaining"])
    assert not set(core.outputs["to_run"]) & set(core.outputs["completed"])


def test_a_failed_term_leaves_the_batch_and_waits_in_remaining():
    core = FakeCore(terms=8)
    run(core)
    core.searched |= {"t000", "t001", "t002", "t003"}
    core.failed = {"t004"}  # Serper gave up on it (e.g. no country code)
    run(core)
    assert core.outputs["to_run"] == ["t005", "t006", "t007"]
    assert "t004" in core.outputs["remaining"]


def test_searched_terms_are_given_placed_or_reused():
    core = FakeCore(terms=6, searched={"t005"})  # t005 searched before this node
    run(core)
    core.searched |= {"t000", "t001", "t002", "t003", "t004"}
    run(core)
    assert core.records["t000"] == "placed" and core.records["t005"] == "reused"
    assert "t000:c-t000" in core.outputs["places"]


def test_no_call_carries_the_whole_group_and_it_says_how_long_it_took():
    core = FakeCore(terms=3000)
    done = run(core)
    assert core.biggest_call <= 5 and "took_ms" in done


def test_it_looks_again_soon_while_busy_rarely_when_idle():
    assert run(FakeCore(terms=3))["again_in"] == search_group_places.SOON
    assert run(FakeCore(terms=0))["again_in"] == search_group_places.LOOK_AGAIN
