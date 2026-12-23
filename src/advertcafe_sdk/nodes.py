"""`sdk.nodes`: external pipeline nodes — a node type whose work runs here, in your process, while advert.cafe draws
it on the canvas, connects it and counts its outputs. Routes: /api/v1/sdk (core: app/lib/sdk/endpoints/nodes.py).

    sdk.nodes.register([spec, ...], runner="my-mac")      # the types, shown in the canvas toolbox under "External"
    sdk.nodes.placed("ext:serper_places")                 # where a person put one: [{id, pipeline_id, settings,
                                                          #   enabled, lines_in, last_run_at, last_error}]
    sdk.nodes.get(node_id)
    sdk.nodes.coming_in(node_id, limit=25)                # what waits at its input, first first
    sdk.nodes.terms(node_id, "sent")                      # {"ids": [...], "counts": {"sent", "done", "failed"}}
    sdk.nodes.record_terms(node_id, ids, "done")          # a recorded term never comes in again
    sdk.nodes.replace_terms(node_id, "to_run", ids)       # a search-term output, in this order
    sdk.nodes.add_items(node_id, "places", [{"key", "data"}])   # an item output; a key already there is kept
    sdk.nodes.items(node_id, "places", after=None, limit=100)
    sdk.nodes.ran(node_id, error=None)                    # after each tick: the card's last run (and why it failed)

Every method but `register` works for one client: `client=` or the SDK's `client_id`.
A spec: see nodes/README.md in this repo.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class Nodes(Namespace):
    def _node(self, node_id: str, client: str | None) -> str:
        return f"/sdk/clients/{self._client(client)}/nodes/{seg(node_id)}"

    def register(self, specs: list[dict], runner: str | None = None) -> list[str]:
        """Create or replace these node types. Returns their keys. A bad spec: `AdvertcafeValidationError` naming it."""
        return self._t.post("/sdk/node-types", {"specs": specs, "runner": runner})["registered"]

    def placed(self, type_key: str, *, client: str | None = None) -> list[dict]:
        return self._t.get(f"/sdk/clients/{self._client(client)}/nodes", params={"type": type_key})

    def get(self, node_id: str, *, client: str | None = None) -> dict:
        return self._t.get(self._node(node_id, client))

    def coming_in(self, node_id: str, limit: int = 25, searched: str | None = None, *,
                  client: str | None = None) -> list[dict]:
        """Search terms as {id, query, query_sent, country, gl, location, group_id}; items as {key, position, data}.
        ``searched``: "places:yes" only terms whose Places search was done before (any way), "places:no" the rest."""
        params = {"limit": limit}
        if searched:
            params["searched"] = searched
        return self._t.get(f"{self._node(node_id, client)}/coming-in", params=params)

    def terms(self, node_id: str, state: str = "sent", *, client: str | None = None) -> dict:
        return self._t.get(f"{self._node(node_id, client)}/terms", params={"state": state})

    def record_terms(self, node_id: str, ids: list[str], state: str, *, client: str | None = None) -> dict:
        return self._t.put(f"{self._node(node_id, client)}/terms", {"ids": ids, "state": state})

    def record_items(self, node_id: str, keys: list[str], state: str, reason: str | None = None, *,
                     client: str | None = None) -> dict:
        """A node that takes items says what it did with them: "sent", "done" or "failed", with a note (``reason``:
        why it failed, or what a sent one waits on). A recorded item never comes in again. At most 1,000 keys."""
        return self._t.put(f"{self._node(node_id, client)}/item-records",
                           {"keys": keys, "state": state, "reason": reason})

    def recorded_items(self, node_id: str, state: str = "sent", limit: int = 1000, *,
                       client: str | None = None) -> dict:
        """-> {"items": [{"key", "reason"}] oldest first, "counts": {"sent", "done", "failed"}}"""
        return self._t.get(f"{self._node(node_id, client)}/item-records?state={seg(state)}&limit={int(limit)}")

    def replace_terms(self, node_id: str, output: str, ids: list[str], *, client: str | None = None) -> dict:
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/terms", {"ids": ids})

    def search_group_batch(self, node_id: str, kind: str, per_run: int, outputs: dict, give_at_most: int = 0, *,
                           client: str | None = None) -> dict:
        """The node's search group (from its own settings) split by advert.cafe into the batch to search now, the rest
        and the searched, saved at the outputs named in ``outputs`` ({"now", "remaining", "completed"}). Returns
        counts and at most ``give_at_most`` searched term ids whose places the node has not given yet:
        {"now", "new", "remaining", "completed", "to_give": {"handed": [...], "before": [...]}, "more_to_give"}."""
        return self._t.post(f"{self._node(node_id, client)}/search-group-batch",
                            {"kind": kind, "per_run": per_run, "outputs": outputs, "give_at_most": give_at_most})

    def sort(self, node_id: str, rules: list[dict], otherwise: str, *, client: str | None = None) -> dict:
        """Every lead that comes in at the node's lead input, at the output of the first rule that holds (else
        ``otherwise``), saved by advert.cafe in one SQL statement it compiles from the rules (advertcafe_sdk.rules).
        Returns {"counts": {output: leads}, "took_ms": 840}."""
        return self._t.post(f"{self._node(node_id, client)}/sort", {"rules": rules, "otherwise": otherwise})

    def source_leads(self, node_id: str, output: str, *, client: str | None = None) -> dict:
        """The leads of the search groups the node's own settings choose (Country, Search group, every kind), saved
        by advert.cafe at its lead output ``output``, in one query next to the data. Returns {output: count}."""
        return self._t.post(f"{self._node(node_id, client)}/source-leads", {"output": output})

    def add_items(self, node_id: str, output: str, items: list[dict], moves: bool = False, *,
                  client: str | None = None) -> dict:
        """Items at an output; a key already there gets the new data. ``moves``: each item leaves the node's other
        outputs (a sort node, such as Clean links, sorting an item again after its link was resolved)."""
        body = {"items": items, **({"moves": True} if moves else {})}
        return self._t.post(f"{self._node(node_id, client)}/outputs/{seg(output)}/items", body)

    def outputs(self, node_id: str, *, client: str | None = None) -> dict:
        """The node, each output's label, carries and count, and ``total`` (the outputs' sum when they split one set,
        e.g. a search group's to run + completed; else None)."""
        return self._t.get(f"{self._node(node_id, client)}/outputs")

    def output(self, node_id: str, output: str, after: str | None = None, limit: int = 100, *,
               client: str | None = None) -> dict:
        """One page of one output, the same shape whatever it carries: {"node_id", "output", "carries", "count",
        "items": [{"key", "position", "data"}], "next"}. Pass ``next`` as ``after`` for the next page (None: the end)."""
        params = {"limit": limit}
        if after is not None:
            params["after"] = after
        return self._t.get(f"{self._node(node_id, client)}/outputs/{seg(output)}", params=params)

    def read_all(self, node_id: str, output: str, page: int = 500, *, client: str | None = None):
        """Every item of one output, page by page (a generator)."""
        after = None
        while True:
            answer = self.output(node_id, output, after=after, limit=page, client=client)
            yield from answer["items"]
            after = answer["next"]
            if after is None:
                return

    def items(self, node_id: str, output: str, after: int | None = None, limit: int = 100, *,
              client: str | None = None) -> dict:
        params = {"limit": limit}
        if after is not None:
            params["after"] = after
        return self._t.get(f"{self._node(node_id, client)}/outputs/{seg(output)}/items", params=params)

    def ran(self, node_id: str, error: str | None = None, again_in: int | None = None, *,
            client: str | None = None) -> dict:
        """After a run: the card's last run and error; ``again_in`` seconds when it has more to do (None: advert.cafe
        runs it again at its heartbeat, or when something it reads changes)."""
        return self._t.post(f"{self._node(node_id, client)}/ran", {"error": error, "again_in": again_in})
