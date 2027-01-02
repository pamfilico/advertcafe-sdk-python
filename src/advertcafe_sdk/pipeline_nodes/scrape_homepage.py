"""Scrape homepage (SDK) (external): the homepage of each lead that comes in is asked for, once, from crawlfast or the
crawl service. It has an input only: the pages land in crawlfast, and "Crawled already? (crawlfast)" sorts the leads
again. It sends traffic to the websites, so it stays off until switched on.

    SPEC              input "leads", no outputs, setting "Crawler": crawlfast (default) or crawl service
    tick(sdk, node)   one run. Example: {"asked": 18, "already_asked": 2, "failed": 1, "waited": 21,
                      "crawler": "crawlfast", "again_in": 30}

    a lead that comes in (sdk.leads.ask_for_homepages, then record_leads)     the card
    ------------------------------------------------------------------------  ----------------------------------
    its homepage asked for (or already asked)                                 done
    no website, or the crawler refused it                                     failed, with the reason
    not taken yet (20 a run)                                                  waiting

The node makes no call of its own to a crawler: advert.cafe asks the one the node names. Why (owner, 2026-12-26):
"is there a home page scraper sdk for crawlfast? input only", and "node needs sdk to fetch info and work with both
crawl and crawlfast repos and node needs to be http independent". Put it after "Crawled already? (crawlfast)" →
"Not crawled": a lead crawlfast already has never reaches it.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Leads per run, and seconds until it looks again
PER_RUN = 20
SOON = 30
EVERY_MINUTE = 60

SPEC = {
    "key": "ext:scrape_homepage",
    "title": "Scrape homepage (SDK)",
    "scope": LEADS,
    "category": categories.WEBSITE,
    "about": "Asks for the homepage of each lead that comes in, once, from crawlfast or the crawl service.",
    "help": "Connect \"Not crawled\" from Crawled already? (crawlfast). Each lead's website, for example "
            "subrosa.rent, is crawled once; the page is kept in crawlfast, and Crawled already? sorts the lead again "
            "within 5 minutes.",
    "icon": "scrape",
    # it sends traffic to the websites: switched on by a person
    "asks_first": True,
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [],
    "settings": [{"key": "crawler", "label": "Crawler", "default": "crawlfast",
                  "options": [{"value": "crawlfast", "label": "crawlfast"},
                              {"value": "crawl_service", "label": "Crawl service"}]}],
}


def tick(sdk, node: dict) -> dict:
    if not node["enabled"]:
        return {"not_asked": "switched off", "again_in": EVERY_MINUTE}
    crawler = (node["settings"] or {}).get("crawler") or "crawlfast"
    lead_ids = [lead["id"] for lead in sdk.nodes.coming_in(node["id"], limit=PER_RUN)]
    outcomes = sdk.leads.ask_for_homepages(lead_ids, crawler) if lead_ids else {}
    # a lead advert.cafe did not find (deleted since) is recorded too, or it would wait here forever
    outcomes.update({lead_id: {"asked": False, "reason": "no such lead"} for lead_id in lead_ids
                     if lead_id not in outcomes})
    # each lead "asked" (or "already asked"), or "failed" with why
    if outcomes:
        sdk.nodes.record_leads(node["id"], [{"lead_id": lead_id, "state": "asked" if outcome["asked"] else "failed",
                                             "reason": outcome["reason"]} for lead_id, outcome in outcomes.items()])
    asked = [outcome for outcome in outcomes.values() if outcome["asked"]]
    return {"asked": sum(1 for outcome in asked if not outcome["reason"]),
            "already_asked": sum(1 for outcome in asked if outcome["reason"]),
            "failed": len(outcomes) - len(asked), "waited": len(lead_ids), "crawler": crawler,
            "again_in": SOON if len(lead_ids) >= PER_RUN else EVERY_MINUTE}


NODE = ExternalNode(SPEC, tick)
