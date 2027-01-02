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
    sdk.nodes.fill_terms(node_id, "remaining", {"state": "to_run", …}, except_outputs=["to_run"])   # filled by core
    sdk.nodes.fed_terms(node_id, "to_run", "failed")      # its terms the next node recorded "failed"
    sdk.nodes.add_items(node_id, "places", [{"key", "data"}])   # an item output; a key already there is kept
    sdk.nodes.items(node_id, "places", after=None, limit=100)
    sdk.nodes.ran(node_id, error=None)                    # after each tick: the card's last run (and why it failed)

Every method but `register` works for one client: `client=` or the SDK's `client_id`.
A spec: see nodes/README.md in this repo.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg

#: How long grouping a client's saved results may take: 436,000 took 13-18 s (2027-01-02); advert.cafe stops at 120
GROUPING_SECONDS = 110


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

    def forget_items(self, node_id: str, state: str, reason: str | None = None, *, client: str | None = None) -> dict:
        """The node's records in ``state`` (with that ``reason``) removed, so those items come in again.
        -> {"forgotten": 108}"""
        return self._t.post(f"{self._node(node_id, client)}/item-records/forget", {"state": state, "reason": reason})

    def replace_terms(self, node_id: str, output: str, ids: list[str], *, client: str | None = None) -> dict:
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/terms", {"ids": ids})

    def fill_terms(self, node_id: str, output: str, term_filter: dict, except_outputs: list[str] | None = None, *,
                   client: str | None = None) -> dict:
        """A search-term output filled by advert.cafe from a filter, no ids sent: {"kind", "country", "search_group",
        "state"} less the terms at ``except_outputs`` of the node. Written only when it changed:
        {"count": 8317, "changed": False}."""
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/terms",
                           {"filter": term_filter, "except_outputs": except_outputs or []})

    def fed_terms(self, node_id: str, output: str, state: str = "failed", *, client: str | None = None) -> list[str]:
        """The terms at ``output`` that a node its lines feed recorded in ``state`` (e.g. Serper gave up: "failed")."""
        return self._t.get(f"{self._node(node_id, client)}/outputs/{seg(output)}/fed-terms",
                           params={"state": state})["ids"]

    def fill_outputs_with_grouped_serper_results(self, node_id: str, kind: str, terms_from, outputs: dict,
                                                 client: str | None = None) -> dict:
        """Two item outputs filled by advert.cafe with saved Serper results grouped by key, so no result travels:
        ``outputs["grouped"]`` one item per key (``kind`` "places": a place, the same cid is one place; "search": a
        website, social account or directory page), ``outputs["not_keyed"]`` one per result not keyed yet.
        ``terms_from``: "coming_in" (the search terms of the items at the node's input) or {"country", "search_group"}.
        -> {"grouped", "not_keyed", "results", "added", "removed"} and "redirects" (search). No lead is made or
        merged."""
        return self._t.put(f"{self._node(node_id, client)}/outputs/grouped-serper-results",
                           {"kind": kind, "terms_from": terms_from, "outputs": outputs}, timeout=GROUPING_SECONDS)

    # Off (owner, 2026-12-28: core knows no node): fill_outputs_with_grouped_serper_results.
    # def deduped_places(self, node_id: str, outputs: dict, client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/deduped-places", {"outputs": outputs})

    def snippet_scores(self, node_id: str, outputs: dict, most: int = 1000, client: str | None = None,
                       signal: str = "lead_snippet") -> dict:
        """One run of Snippet score (SDK), done by advert.cafe: the AI service's answers collected and the scored items
        put at ``outputs`` ({"scored", "failed_to_score"}) with "snippet_score" in their data, then up to ``most`` of
        what waits sent. -> {"scored", "failed_to_score", "failed", "by_rule", "nothing_to_read", "sent", "refused",
        "on_the_way"}, or {"not_sent": why} (no AI key, no prompt), or with "switched_off": why (OpenAI has no credits left).
        ``signal``: whose schemas, "lead_snippet" or "competitor_snippet"."""
        return self._t.post(f"{self._node(node_id, client)}/snippet-scores",
                            {"outputs": outputs, "most": most, "signal": signal})

    def score_leads_coming_in(self, node_id: str, signal: str = "lead_snippet", prompt: str = "latest",
                              rescore: bool = False, client: str | None = None) -> dict:
        """The leads at the node's input without a ``signal`` score sent to be scored (an AI call each), up to 1,000 a
        call; one with a score or on its way is not sent again. Read the scores with ``sort`` (rules.score).
        -> {"to_collect": 0, "on_the_way": 40, "sent": {"sent": 40, "by_rule": 0, "failed": 0}}, or with "not_sent" or
        "switched_off": why."""
        return self._t.post(f"{self._node(node_id, client)}/coming-in/scores",
                            {"signal": signal, "prompt": prompt, "rescore": rescore})

    # Off (owner, 2026-12-28: core knows no node): Create lead uses sdk.serper.leads_from_raw_items and
    # add_leads_at_output.
    # def create_leads(self, node_id: str, output: str, most: int = 500, client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/create-leads", {"output": output, "most": most})

    def remove_leads(self, node_id: str, removed: str = "removed", kept: str = "kept", most: int = 500,
                     client: str | None = None) -> dict:
        """One run of Remove leads (SDK), done by advert.cafe: up to ``most`` waiting leads deleted (put at ``removed``),
        except prospect and above (put at ``kept``). Raw results are never touched.
        -> {"removed": 480, "kept": 20, "failed": 0, "waited": 500}, or {"not_removed": "switched off"}"""
        return self._t.post(f"{self._node(node_id, client)}/remove-leads",
                            {"removed": removed, "kept": kept, "most": most})

    # Off (owner, 2026-12-28: core knows no node): Crawled already? uses sdk.crawlfast.lead_websites and record_leads.
    # def sort_by_crawlfast(self, node_id: str, outputs: dict | None = None, most: int = 1000,
    #                       client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/sort-by-crawlfast", {
    #         "outputs": outputs or {verdict: verdict for verdict in ("full", "homepage", "problem", "unchecked", "none")},
    #         "most": most})

    def sort_by_crawl_problem(self, node_id: str, outputs: dict, most: int = 1000, client: str | None = None) -> dict:
        """One run of Crawl problems (SDK), done by advert.cafe: up to ``most`` waiting leads, each at the output of
        its crawl problem's kind (reads only). ``outputs``: {kind: the node's output key}.
        -> {"bot_check": 14, "server_error": 13, …, "no_problem": 0, "waited": 54, "sorted_again": 0}"""
        return self._t.post(f"{self._node(node_id, client)}/sort-by-crawl-problem", {"outputs": outputs, "most": most})

    def score_homepages(self, node_id: str, outputs: dict, client: str | None = None,
                        signal: str = "lead_homepage") -> dict:
        """One run of Homepage score (SDK), done by advert.cafe: its leads sorted by their homepage score; switched on,
        the unscored ones sent to be scored. ``signal``: lead_homepage or competitor_homepage. ``outputs``: {"above", "below", "failed", "other_schema"} -> the node's
        output keys. -> {"above": 31, "below": 140, "failed": 2, "other_schema": 0, "waiting": 25, "sent": True}"""
        return self._t.post(f"{self._node(node_id, client)}/homepage-scores",
                            {"outputs": outputs, "signal": signal})

    def extract_from_leads(self, node_id: str, what: str, most: int = 1000, client: str | None = None) -> dict:
        """One run of Extract emails / phones / logos (SDK), done by advert.cafe: the waiting leads' saved pages read
        by crawlfast, each lead recorded. ``what``: "emails", "phones" or "logos".
        -> {"has": 31, "none": 12, "failed": 2, "waiting_for_pages": 5, "waited": 50}"""
        return self._t.post(f"{self._node(node_id, client)}/extract", {"what": what, "most": most})

    def ask_homepage_questions(self, node_id: str, client: str | None = None) -> dict:
        """One run of Ask about the homepage (SDK), done by advert.cafe: its leads sorted by their answers; switched on,
        the questions not answered yet asked. -> {"answered": 48, "failed": 2, "question:homepage.main_business:dealer": 9}"""
        return self._t.post(f"{self._node(node_id, client)}/homepage-questions", {})

    # Off (owner, 2026-12-28: core knows no node): Scrape homepage uses sdk.leads.ask_for_homepages and record_leads.
    # def scrape_homepages(self, node_id: str, most: int = 20, client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/scrape-homepages", {"most": most})

    # Off (owner, 2026-12-28: core knows no node): Mark leads uses sort and set_status_of_leads_at_output.
    # def mark_leads(self, node_id: str, marked: str = "marked", kept: str = "kept", most: int = 500,
    #                client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/mark-leads",
    #                         {"marked": marked, "kept": kept, "most": most})

    # Off (owner, 2026-12-28: core knows no node): fill_outputs_with_grouped_serper_results.
    # def deduped_search(self, node_id: str, outputs: dict, client: str | None = None) -> dict:
    #     return self._t.post(f"{self._node(node_id, client)}/deduped-search", {"outputs": outputs})

    def deduped_country(self, node_id: str, outputs: dict, client: str | None = None) -> dict:
        """The node's country: its deduped places and search results joined on their website (a search result joins
        the one place with that website; a chain's site stays its own item), saved by advert.cafe at ``outputs``
        ({"website", "facebook", "instagram", "other_social", "directory", "maps_only", "not_deduped"}).
        -> {"website": 812, …, "not_deduped": 1683, "redirects": 1110, "places", "search", "added", "removed"}"""
        return self._t.post(f"{self._node(node_id, client)}/deduped-country", {"outputs": outputs})

    def record_leads(self, node_id: str, records: list[dict], client: str | None = None) -> dict:
        """A node that takes leads says what it did with each: ``records`` [{"lead_id", "state", "reason"}] (at most
        1,000). ``state``: "asked", "sent", "done", "failed", or one of the node's lead outputs (the lead is put there,
        the reason shown in the leads dialog). A recorded lead never comes in again.
        -> {"recorded": 18, "at_outputs": {"full": 120, …}}"""
        return self._t.put(f"{self._node(node_id, client)}/lead-records", {"records": records})

    def leads_recorded_longest_ago(self, node_id: str, state: str, older_than_seconds: int, limit: int = 500,
                                   client: str | None = None) -> list[str]:
        """The leads the node recorded in ``state`` at least ``older_than_seconds`` ago, the oldest first (what it
        sorts again), at most ``limit`` (1,000)."""
        return self._t.get(f"{self._node(node_id, client)}/lead-records",
                           params={"state": state, "older_than_seconds": older_than_seconds,
                                   "limit": limit})["lead_ids"]

    def add_leads_at_output(self, node_id: str, output: str, lead_ids: list[str], client: str | None = None) -> dict:
        """These leads (at most 1,000) put at one of the node's lead outputs, a lead already there kept.
        -> {"added": 480, "at_output": 1301}"""
        return self._t.post(f"{self._node(node_id, client)}/outputs/{seg(output)}/leads", {"lead_ids": lead_ids})

    def set_status_of_leads_at_output(self, node_id: str, output: str, status: str, most: int = 500,
                                      client: str | None = None) -> dict:
        """The leads at one of the node's lead outputs given ``status`` (before prospect: new, candidate, qualified,
        rejected …), at most 500 a call, each with a journey row; a lead at prospect and above never changes. An empty
        status changes nothing. -> {"status_set": 480, "status_locked": 20}"""
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/lead-status",
                           {"status": status, "most": most})

    def sort(self, node_id: str, rules: list[dict], otherwise: str | None = None, client: str | None = None) -> dict:
        """Every lead (or item) that comes in at the node's input, at the output of the first rule that holds (else
        ``otherwise``; None: at no output, it waits), saved by advert.cafe in one SQL statement it compiles from the rules (advertcafe_sdk.rules).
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

    def set_items(self, node_id: str, output: str, items: list[dict], *, client: str | None = None) -> dict:
        """The output holds exactly these items afterwards. For a source whose output is a view of saved data, so what
        left the data leaves the canvas too. -> {"added": 2, "removed": 1, "items": 124}"""
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/items", {"items": items})

    def fill_answers(self, node_id: str, output: str, of_output: str = "done", *, client: str | None = None) -> dict:
        """An output that carries "pricing", "features", "content", "contacts", "metadata" or "socials", filled by
        advert.cafe: one item per competitor at the node's ``of_output``, so no answer travels. Read back
        (``read_all``, or ``coming_in`` of the node after it), each item's data holds the answer under that name.
        -> {"added": 3, "removed": 1, "items": 151}"""
        return self._t.put(f"{self._node(node_id, client)}/outputs/{seg(output)}/items", {"of_output": of_output})

    def place_found(self, node_id: str, what: str, competitor_ids: list[str], outputs: dict, *,
                    client: str | None = None) -> dict:
        """Outputs that carry "sitemap" or "link": what was found at these competitors (at most 10), one item each, placed
        by advert.cafe in place of what was there of them. ``what``: "sitemaps", outputs {"sitemaps": "<output>"}, or
        "sitemap_links", outputs {"crawled": …, "not_crawled": …}. -> {"crawled": 96, "not_crawled": 1204}"""
        return self._t.put(f"{self._node(node_id, client)}/found-items",
                           {"what": what, "competitor_ids": competitor_ids, "outputs": outputs})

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

    def ran(self, node_id: str, error: str | None = None, again_in: int | None = None, switch_off: bool = False,
            client: str | None = None) -> dict:
        """After a run: the card's last run and error; ``again_in`` seconds when it has more to do (None: advert.cafe
        runs it again at its heartbeat, or when something it reads changes). ``switch_off``: the node goes off and its
        card keeps ``error``, until a person switches it on again (e.g. no credits left)."""
        return self._t.post(f"{self._node(node_id, client)}/ran",
                            {"error": error, "again_in": again_in, "switch_off": switch_off})
