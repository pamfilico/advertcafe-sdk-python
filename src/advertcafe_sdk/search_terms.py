"""`sdk.search_terms`: the search terms of a client's search groups.

    sdk.search_terms.lists(kind="places", country="croatia", search_group="4492…")
    # {"to_run": ["1a2b…", …], "completed": [...]}   in run order: the first is the next to search
    # search_group: a group id, "all:places" (every Places group of the country), or None (the country's groups)

The same lists core's own "Search group: places" node saves (core: lib/search_groups/search_terms/lists.py).
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class SearchTerms(Namespace):
    def lists(self, kind: str = "places", country: str | None = None, search_group: str | None = None, *,
              client: str | None = None) -> dict:
        params = {"kind": kind}
        if country:
            params["country"] = country
        if search_group:
            params["search_group"] = search_group
        return self._t.get(f"/sdk/clients/{self._client(client)}/search-terms/lists", params=params)

    def found(self, ids: list[str], kind: str = "places", *, client: str | None = None) -> dict:
        """What a search already found for each term, read back from advert.cafe (at most 1,000 ids):
        {"1a2b…": {"completed": True, "places": [{"title", "cid", "website", "phone", "address", "page",
        "position", "lead_id", …}]}}. Spends nothing."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/search-terms/found", {"ids": ids, "kind": kind})

    def save_results(self, term_id: str, results: list[dict], kind: str = "places", *,
                     client: str | None = None) -> dict:
        """Save what one term's search returned, as it came (each with its "page" and "position"; no dedup):
        {"saved": 20, "already": 0}. "already": rows saved before (a retry), kept once."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/search-terms/{seg(term_id)}/results",
                            {"kind": kind, "results": results})
