"""`sdk.crawlfast`: what crawlfast holds of a client's lead websites, asked by advert.cafe through the client's crawlfast
connector (core: lib/crawlfast_websites.py). No crawlfast address or key here.

    sdk.crawlfast.lead_websites(["<lead id>", …])     # at most 2,000
    # {"<lead id>": {"website": "https://subrosa.rent", "found": {"website_id", "homepage", "goals", "pages_done",
    #                "pages_with_problem", "pages_failed", "problems"} | None}}
    sdk.crawlfast.check_homepages(["<website id>", …])   # {"queued": 640}: crawlfast checks those homepages
    sdk.crawlfast.heal_homepages(["<website id>", …])    # {"queued": 12}: a bad homepage file read or crawled again
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class Crawlfast(Namespace):
    def lead_websites(self, lead_ids: list[str], *, client: str | None = None) -> dict:
        """What crawlfast holds of each lead's website: {lead id: {"website", "found"}}; found None: nothing."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/crawlfast/lead-websites",
                            {"lead_ids": lead_ids})["leads"]

    def check_homepages(self, website_ids: list[str], *, client: str | None = None) -> dict:
        """crawlfast's homepage check queued for these websites. -> {"queued": 640}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/crawlfast/homepage-checks",
                            {"website_ids": website_ids})

    def heal_homepages(self, website_ids: list[str], *, client: str | None = None) -> dict:
        """crawlfast's homepage heal queued for these websites (file read again, or that page crawled again).
        -> {"queued": 12}"""
        return self._t.post(f"/sdk/clients/{self._client(client)}/crawlfast/homepage-heals",
                            {"website_ids": website_ids})
