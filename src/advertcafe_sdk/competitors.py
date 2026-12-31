"""The client's competitors: `sdk.competitors`. A competitor is not a lead: it has its own status (candidate, qualified,
rejected) and its own steps.

    saved()                              every one nobody rejected, as items [{"key": "<id>", "data": {...}}] (a generator)
    run_step(step, ids, …)               homepage, homepage_contacts, homepage_score, site, site_contacts, features,
                                         pricing, content: started once each, and where each stands
    advance_market_stage(stage, ids)     one run of one stage of the market table: collect, rows, place, ours, kano
    mark(ids, status)                    a pipeline's decision; a person's is never changed
    scores(ids)                          {"<id>": {"homepage_score", "snippet_score", "tier", "status", "status_set_by"}}
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg

#: A market table run asks the AI several questions at once; each takes up to ~3 minutes
LONG_RUN_SECONDS = 300


class Competitors(Namespace):
    def _home(self, client: str | None) -> str:
        return f"/sdk/clients/{self._client(client)}/competitors"

    def saved(self, *, client: str | None = None):
        after = None
        while True:
            answer = self._t.get(f"{self._home(client)}/saved", params={"after": after} if after else {})
            yield from answer["items"]
            after = answer["next_after"]
            if after is None:
                return

    def run_step(self, step: str, competitor_ids: list[str], *, start: bool = True, retry_failed: bool = False,
                 client: str | None = None) -> dict:
        """At most 200. -> {"states": {"<id>": {"state": waiting | asked | done | none | failed, "reason"}}, "items":
        {"<id>": what a pipeline carries of it}, "started": 12, "collected": 7}. Asking again starts nothing twice."""
        return self._t.post(f"{self._home(client)}/steps/{seg(step)}",
                            {"competitor_ids": competitor_ids, "start": start, "retry_failed": retry_failed})

    def moved(self, step: str, node_id: str, *, client: str | None = None) -> list[str]:
        """The competitors at the node's outputs whose step has ended again since they were put there, at most 200.
        Example: at "failed", but the website is saved since."""
        return self._t.get(f"{self._home(client)}/steps/{seg(step)}/moved", params={"node_id": node_id})["competitor_ids"]

    def advance_market_stage(self, stage: str, competitor_ids: list[str], *, client: str | None = None) -> dict:
        """One run of one stage of the market table (collect, rows, place, ours, kano): -> {"states": {"<id>": done |
        waiting | none}, "left": 3100, "cost_usd": 0.06, …}. "not_run": an earlier stage is not finished. Costs AI; up
        to ~3 minutes."""
        return self._t.post(f"{self._home(client)}/market-features/{seg(stage)}", {"competitor_ids": competitor_ids},
                            timeout=LONG_RUN_SECONDS)

    def mark(self, competitor_ids: list[str], status: str, *, client: str | None = None) -> dict:
        return self._t.post(f"{self._home(client)}/status", {"competitor_ids": competitor_ids, "status": status})

    def scores(self, competitor_ids: list[str], *, client: str | None = None) -> dict:
        return self._t.post(f"{self._home(client)}/scores", {"competitor_ids": competitor_ids})
