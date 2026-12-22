"""`sdk.seo`: a client's SEO work: audit runs, actions (its to-do list), target searches and its offering.
Routes: /api/v1/seo/client/<client_id>/...

    sdk.seo.audit_runs.create({"source": "advertcafe-seo 0.1.0", "repo": "acme/site", "app": "web",
                               "commit_sha": "8fab564d…", "report_md": "# web …", "actions": [
                                   {"key": "SHARE-03:/en/pricing", "kind": "technical",
                                    "title": "The pricing page has no share image", "why": "…", "how": "…",
                                    "target": "/en/pricing", "language": "en", "priority": 30, "details": {}}]})
    # {"run_id": "…", "counts": {"new": 4, "still_open": 21, "fixed": 3, "came_back": 1, "dismissed": 2}}
    sdk.seo.audit_runs.list()                 # newest first: [{id, created_at, app, repo, commit_sha, counts}]
    sdk.seo.audit_runs.get(run_id)            # one run, with its report_md

    sdk.seo.actions.list()                    # open first, then by priority: [{id, key, kind, title, why, how,
                                              #   target, language, priority, status, run_state, last_run_id, …}]
    sdk.seo.actions.add([{"kind": "listing", "title": "Get listed on example.test"}])
    sdk.seo.actions.set_status(action_id, "done")     # open | done | dismissed

    sdk.seo.keywords.list()                   # {product, topic_words, markets, google_days, rows: [...]}
    sdk.seo.keywords.import_rows("United Kingdom", "English", [{"keyword", "search_volume", "cpc", "competition"}])
    sdk.seo.keywords.import_rows(…, suggested=True)   # the plugin's guesses: wait for Keep / Remove
    sdk.seo.keywords.keep(keyword_id)         # a suggested search becomes a target
    sdk.seo.keywords.remove(keyword_id)       # remove a suggested one (refused for others)
    sdk.seo.offering.get()                    # {product, topic_words, markets, …}
    sdk.seo.offering.put({...})

An audit run matches its actions by `key`: new, still open, fixed (open before, not found now), came back (fixed
before, found again). Dismissed actions and actions without a key (typed by hand) are never touched by a run.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg

#: What `actions.set_status` accepts.
ACTION_STATUSES = ("open", "done", "dismissed")


class _SeoPart(Namespace):
    def _seo(self, client: str | None) -> str:
        return f"/seo/client/{self._client(client)}"


class AuditRuns(_SeoPart):
    def create(self, run: dict, *, client: str | None = None) -> dict:
        """`POST /seo/client/<id>/audit-runs`: record one plugin run and bring its actions up to date.
        Returns {"run_id", "counts"}. Every action needs a `key` and a `title` (else `AdvertcafeValidationError`)."""
        return self._t.post(f"{self._seo(client)}/audit-runs", run)

    def list(self, *, client: str | None = None) -> list[dict]:
        """`GET /seo/client/<id>/audit-runs`: the runs, newest first, each with its counts."""
        return self._t.get(f"{self._seo(client)}/audit-runs")

    def get(self, run_id: str, *, client: str | None = None) -> dict:
        """`GET /seo/client/<id>/audit-runs/<run_id>`: one run with its report."""
        return self._t.get(f"{self._seo(client)}/audit-runs/{seg(run_id)}")


class Actions(_SeoPart):
    """The client's SEO actions (the server calls them suggestions: `/suggestions`)."""

    def list(self, *, client: str | None = None) -> list[dict]:
        """`GET /seo/client/<id>/suggestions`: open first, then by priority."""
        return self._t.get(f"{self._seo(client)}/suggestions")

    def add(self, items: list[dict], *, client: str | None = None) -> list[dict]:
        """`POST /seo/client/<id>/suggestions`: save actions typed by hand ({kind, title, why?, target?, language?,
        priority?, source?, details?}); an open one with the same title is updated, not added twice."""
        return self._t.post(f"{self._seo(client)}/suggestions", {"items": items})

    def set_status(self, action_id: str, status: str, *, client: str | None = None) -> dict:
        """`PUT /seo/client/<id>/suggestions/<action_id>`: open, done or dismissed."""
        return self._t.put(f"{self._seo(client)}/suggestions/{seg(action_id)}", {"status": status})


class Keywords(_SeoPart):
    """Target searches: saved searches with their monthly numbers per market and the site's Google position."""

    def list(self, *, client: str | None = None) -> dict:
        """`GET /seo/client/<id>/keywords`: {product, topic_words, markets, google_days, rows}. Spends nothing."""
        return self._t.get(f"{self._seo(client)}/keywords")

    def import_rows(self, location_name: str, language_name: str, rows: list[dict], *,
                    suggested: bool = False, client: str | None = None) -> int:
        """`POST /seo/client/<id>/keywords/import`: save numbers already bought elsewhere (free).
        ``rows``: [{keyword, search_volume, cpc, competition}]. Returns how many were saved.

        ``suggested=True``: searches guessed by the SEO plugin. New ones are saved as source "suggested" (the owner
        keeps or removes them on Target searches; they are never checked in Google until kept); a search the
        client already has is left as it is."""
        body = {"location_name": location_name, "language_name": language_name, "rows": rows}
        if suggested:
            body["suggested"] = True
        return self._t.post(f"{self._seo(client)}/keywords/import", body)["saved"]

    def keep(self, keyword_id: str, *, client: str | None = None) -> dict:
        """`PUT /seo/client/<id>/keywords/<kid>` {"keep": true}: a suggested search becomes a target search.
        Returns {id, source}."""
        return self._t.put(f"{self._seo(client)}/keywords/{seg(keyword_id)}", {"keep": True})

    def remove(self, keyword_id: str, *, client: str | None = None) -> dict:
        """`DELETE /seo/client/<id>/keywords/<kid>`: remove a suggested search. The server refuses any other
        (a kept search holds bought numbers). Returns {id, removed}."""
        return self._t.delete(f"{self._seo(client)}/keywords/{seg(keyword_id)}")


class Offering(_SeoPart):
    """What the client sells and to whom: the words target searches are built from."""

    def get(self, *, client: str | None = None) -> dict | None:
        """`GET /seo/client/<id>/offering`."""
        return self._t.get(f"{self._seo(client)}/offering")["offering"]

    def put(self, offering: dict, *, client: str | None = None) -> dict | None:
        """`PUT /seo/client/<id>/offering`: replaces it. Returns it as saved."""
        return self._t.put(f"{self._seo(client)}/offering", {"offering": offering})["offering"]


class Seo(Namespace):
    def __init__(self, transport, default_client: str | None = None):
        super().__init__(transport, default_client)
        self.audit_runs = AuditRuns(transport, default_client)
        self.actions = Actions(transport, default_client)
        self.keywords = Keywords(transport, default_client)
        self.offering = Offering(transport, default_client)
