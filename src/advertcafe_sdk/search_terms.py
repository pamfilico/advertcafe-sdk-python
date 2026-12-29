"""`sdk.search_terms`: the search terms of a client's search groups.

    sdk.search_terms.lists(kind="places", country="croatia", search_group="4492…")
    # {"to_run": ["1a2b…", …], "completed": [...]}   in run order: the first is the next to search
    # search_group: a group id, "all:places" (every Places group of the country), or None (the country's groups)
    sdk.search_terms.find("to_run", country="croatia", search_group="4492…", limit=25,
                          not_recorded={"node_id": "1f3d…", "states": ["handed"]})   # {"ids": [...], "more": True}

The same lists core's own "Search group: places" node saves (core: lib/search_groups/search_terms/lists.py).
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class SearchTerms(Namespace):
    def lists(self, kind: str = "places", country: str | None = None, search_group: str | None = None, *,
              client: str | None = None) -> dict:
        params = {"kind": kind}
        if country:
            params["country"] = country
        if search_group:
            params["search_group"] = search_group
        return self._t.get(f"/sdk/clients/{self._client(client)}/search-terms/lists", params=params)

    def find(self, state: str, kind: str = "places", country: str | None = None, search_group: str | None = None,
             limit: int = 25, ids: list[str] | None = None, not_recorded: dict | None = None, *,
             client: str | None = None) -> dict:
        """The terms in one ``state`` ("to_run" or "completed"), filtered and limited by advert.cafe, in run order:
        {"ids": [...], "more": bool}. ``ids``: only these. ``not_recorded``: {"node_id", "states": ["handed"]} leaves
        out the terms that node recorded in those states. At most 1,000 a call; nothing travels but the answer."""
        body = {"state": state, "kind": kind, "limit": limit}
        for name, value in (("country", country), ("search_group", search_group), ("ids", ids),
                            ("not_recorded", not_recorded)):
            if value is not None:
                body[name] = value
        return self._t.post(f"/sdk/clients/{self._client(client)}/search-terms/find", body)

    def found(self, ids: list[str], kind: str = "places", *, client: str | None = None) -> dict:
        """What a search already found for each term, read back from advert.cafe (at most 1,000 ids):
        {"1a2b…": {"completed": True, "places": [{"title", "cid", "website", "phone", "address", "page",
        "position", "lead_id", …}]}}. Spends nothing."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/search-terms/found", {"ids": ids, "kind": kind})

    # Saving a search's results: sdk.serper.lead_places.save / sdk.serper.lead_search.save (serper.py)
