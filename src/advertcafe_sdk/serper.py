"""`sdk.serper`: what a Serper search returned, saved and read per raw result table in advert.cafe.

    sdk.serper.lead_places.save("1a2b…", [{"page": 1, "position": 1, "title": "Oryx Rent a Car", "cid": "1234…"}])
    # {"saved": 1, "already": 0}   "already": saved before (a retry), kept once
    sdk.serper.lead_search.save("1a2b…", [{"page": 1, "position": 1, "title": "…", "link": "https://…"}])
    sdk.serper.lead_places.found(["1a2b…", …])   # at most 1,000 ids
    sdk.serper.lead_places.key(["<result id>", …])   # their dedup keys (cid, website, social, phone) saved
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

    def key(self, ids: list[str], client: str | None = None) -> dict:
        """The dedup keys of these results (at most 1,000 result ids) worked out again and saved by advert.cafe: cid,
        website (its domain), a social account, phone; several per result, none overwrites another. Raw phase: no lead
        is made or merged. -> {"keyed": 998, "keys": 2710, "not_found": 2}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/{self.path}/keys", {"ids": ids})


class LeadSearch(RawResults):
    path = "lead-search"

    def key(self, ids: list[str], client: str | None = None) -> dict:
        """The dedup key of these search results (at most 1,000 result ids) worked out again and saved by advert.cafe:
        one per result, from its link (a site's domain, a social account, a directory page; "none" for a Google
        redirect, keyed again once resolved). Raw phase. -> {"keyed": 998, "keys": 998, "not_found": 2}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/{self.path}/keys", {"ids": ids})


class CompetitorPlaces(RawResults):
    """save and found only: advert.cafe has no keys, redirects or leads for competitor results."""
    path = "competitor-places"


class CompetitorSearch(RawResults):
    """save and found only (see CompetitorPlaces)."""
    path = "competitor-search"


class LeadsFromRawItems(Namespace):
    def make(self, raw_items: list[dict], *, client: str | None = None) -> dict:
        """Each raw item ({"key", "data": {"source": "places"|"search", "result_ids", …}}, at most 500) made a lead,
        or the live lead it already is; its raw results linked to it. -> {"leads": {"<item key>": "<lead id>"},
        "made": 480, "reused": 20, "no_raw_result": ["<item key>"]}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/leads-from-raw-items", {"items": raw_items})



class CompetitorsFromResults(Namespace):
    def make(self, results: list[dict], status: str = "candidate", *, client: str | None = None) -> dict:
        """Search results ({"key", "data": {"link", "title", …}}, at most 500) made competitors, one per website, or the
        competitor it already is (its status kept). -> {"competitors": {"<key>": "<competitor id>"}, "rows": {"<competitor id>": {…}}, "made": 48, "reused": 12,
        "refused": {"<key>": "not the company's own website"}}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/serper/competitors-from-results",
                            {"items": results, "status": status})


class Serper:
    def __init__(self, transport, default_client: str | None = None):
        #: Google Places results of lead search terms
        self.lead_places = LeadPlaces(transport, default_client)
        #: Google web search results of lead search terms
        self.lead_search = LeadSearch(transport, default_client)
        #: Google Places results of competitor search terms
        self.competitor_places = CompetitorPlaces(transport, default_client)
        #: Google web search results of competitor search terms
        self.competitor_search = CompetitorSearch(transport, default_client)
        #: Leads made from raw items (a deduped place, a cleaned link)
        self.leads_from_raw_items = LeadsFromRawItems(transport, default_client)
        #: Competitors made from search results, one per website
        self.competitors_from_results = CompetitorsFromResults(transport, default_client)
