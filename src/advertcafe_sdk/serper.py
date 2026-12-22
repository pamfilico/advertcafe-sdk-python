"""`sdk.serper`: what a Serper search returned, saved and read per raw result table in advert.cafe.

    sdk.serper.lead_places.save("1a2b…", [{"page": 1, "position": 1, "title": "Oryx Rent a Car", "cid": "1234…"}])
    # {"saved": 1, "already": 0}   "already": saved before (a retry), kept once
    sdk.serper.lead_search.save("1a2b…", [{"page": 1, "position": 1, "title": "…", "link": "https://…"}])
    sdk.serper.lead_places.found(["1a2b…", …])   # at most 1,000 ids
    # {"1a2b…": [{…the result, "page": 1, "position": 1, "result_id": "…", "dedup_key": "cid:1234…"}]}

One object per table (core: lib/serper_results/service.py): the caller picks it. Saved as it came, no dedup, no
lead; "dedup_key" says which results are the same thing (None for a Google redirect: never deduped).
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class RawResults(Namespace):
    #: The table's path in advert.cafe: "lead-places", "lead-search"
    path = ""

    def save(self, term_id: str, results: list[dict], *, client: str | None = None) -> dict:
        """Save what one term's search returned, as it came, each result with its "page" and "position"."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/{self.path}/{seg(term_id)}/results",
                            {"results": results})

    def found(self, ids: list[str], *, client: str | None = None) -> dict:
        """What was saved for each term (only terms with results are in the answer). Spends nothing."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/{self.path}/found", {"ids": ids})

    def google_redirects(self, after: str | None = None, limit: int = 1000, *, client: str | None = None) -> dict:
        """The results whose link is still a Google redirect and that have no answer yet, by id ->
        {"results": [{"result_id", "url"}], "next_after": "<id>" | None}."""
        query = f"?limit={int(limit)}" + (f"&after={seg(after)}" if after else "")
        return self._t.get(f"/sdk/clients/{self._client(client)}/serper/{self.path}/google-redirects{query}")

    def replace_links(self, links: list[dict], *, client: str | None = None) -> dict:
        """The answer for each redirect (at most 1,000): {"result_id", "link"} puts the real link in its place,
        {"result_id", "failed": "no_target"} leaves it; either way the result keeps what happened
        ("redirect_resolution") and is not listed again. -> {"replaced": 2, "failed": 1, "skipped": 0}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/{self.path}/links", {"links": links})


class LeadPlaces(RawResults):
    path = "lead-places"


class LeadSearch(RawResults):
    path = "lead-search"


class Serper:
    def __init__(self, transport, default_client: str | None = None):
        #: Google Places results of lead search terms
        self.lead_places = LeadPlaces(transport, default_client)
        #: Google web search results of lead search terms
        self.lead_search = LeadSearch(transport, default_client)
