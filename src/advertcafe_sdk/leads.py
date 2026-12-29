"""`sdk.leads`: things advert.cafe does for a client's leads (core: lib/leads/).

    sdk.leads.ask_for_homepages(["<lead id>", …], crawler="crawlfast")   # at most 20 leads
    # {"<lead id>": {"asked": True, "reason": None}, "<lead id>": {"asked": True, "reason": "already asked"},
    #  "<lead id>": {"asked": False, "reason": "no website"}}

The homepage is asked for once, from crawlfast (its homepage goal: cloud, then a browser, then a home computer) or the
crawl service; either way the page lands in crawlfast.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace

#: The crawlers a homepage can be asked from
CRAWLERS = ("crawlfast", "crawl_service")


class Leads(Namespace):
    def ask_for_homepages(self, lead_ids: list[str], crawler: str = "crawlfast", *, client: str | None = None) -> dict:
        """Each lead's homepage asked for, once, from ``crawler``. -> {lead id: {"asked", "reason"}}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/leads/homepage-requests",
                            {"lead_ids": lead_ids, "crawler": crawler})["outcomes"]
