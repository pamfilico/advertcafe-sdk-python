"""Crawled already? (crawlfast) (SDK) (external): each lead that comes in sorted by what crawlfast already has of its
website, and whether crawlfast checked it and found it good (asked by host, one call per run). Reads only: nothing is
crawled and no lead is changed, so it has no switch: it runs once placed.

    SPEC              input "leads", outputs "full", "homepage", "problem", "dead", "unchecked", "none"
    tick(sdk, node)   one run. Example: {"full": 120, "homepage": 300, "problem": 80, "unchecked": 900, "none": 400,
                      "failed": 0, "waited": 1000, "problems": {"bot_check": 30}, "again_in": 30}

    a lead that comes in (sdk.crawlfast.lead_websites, then record_leads)     the card
    -------------------------------------------------------------------------  ------------------------------------
    crawlfast checked the whole site: real pages, no bot check, no JS shell,   "Whole website, checked good"
    HTTP under 400
    crawlfast checked the homepage the same way                                "Homepage, checked good"
    crawlfast recorded a problem: bot check, JS shell, refused (403)            "Crawled, with problems"
    crawlfast found the site gone: dead, a 404 homepage, suspended             "Dead website"
    pages saved, but crawlfast never checked them                              "Crawled, not checked"
    crawlfast has nothing of it, or it has no website                          "Not crawled"

Why (owner, 2026-12-26: "website is mostlikely already scraped so it should check first using crawl service"; then,
when it counted saved pages only: "not good enough then its garbage info. doesnt crawlfast have a failure logs
jsshell bot etc?"): a saved page can hold a 403 refusal, a bot check or a JS splash.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Leads per run (one crawlfast call), and seconds until it looks again
PER_RUN = 1000
SOON = 30
EVERY_MINUTE = 60
#: verdicts -> this node's output keys (the same names)
OUTPUTS = {verdict: verdict for verdict in ("full", "homepage", "problem", "dead", "unchecked", "none")}

SPEC = {
    "key": "ext:crawled_in_crawlfast",
    "title": "Crawled already? (crawlfast)",
    "scope": LEADS,
    "category": categories.WEBSITE,
    "about": "Has crawlfast crawled the lead's website already, and did it check it was the real site? Reads only.",
    "help": "Connect qualified leads. Each is looked up in crawlfast by its website, for example subrosa.rent. Only "
            "\"checked good\" is the real site: a saved page can be a bot check, a 403 refusal or an empty JavaScript "
            "page.",
    "icon": "crawl",
    # every lead goes to exactly one output, so the card's total is their sum
    "total": "sum",
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    # The leads dialog: each lead's reason, and a Details button with crawlfast's record of its website (core)
    "lead_details_from": "crawlfast.website",
    "outputs": [
        {"key": "full", "label": "Whole website, checked good", "carries": "lead", "has_reason": True,
         "help": "Crawlfast crawled the whole site and checked it: real pages, no bot check, no empty JavaScript page."},
        {"key": "homepage", "label": "Homepage, checked good", "carries": "lead", "has_reason": True,
         "help": "Crawlfast fetched the homepage and checked it: the real page, not a bot check or a refusal."},
        {"key": "problem", "label": "Crawled, with problems", "carries": "lead", "has_reason": True,
         "help": "Crawlfast recorded a problem, for example a bot check (\"Just a moment...\"), an empty JavaScript "
                 "page or a 403 refusal. It may still be read another way (a browser, a home address)."},
        {"key": "dead", "label": "Dead website", "carries": "lead", "has_reason": True,
         "help": "The website is gone: it does not answer, its homepage is not found (404) or the hosting is "
                 "suspended. No way of crawling helps, for example a domain that expired."},
        {"key": "unchecked", "label": "Crawled, not checked", "carries": "lead", "has_reason": True,
         "help": "Crawlfast has pages of the site but never checked them: they may be good or a bot check."},
        {"key": "none", "label": "Not crawled", "carries": "lead", "has_reason": True,
         "help": "Crawlfast has nothing of its website, or the lead has no website."},
    ],
    "settings": [],
}


#: Leads sorted again per run: at "unchecked" once their check had 5 minutes, at "problem" after 30 minutes (a healed
#: homepage moves them out), at "none" after a minute (a homepage asked for since moves them on: Scrape homepage)
SORT_AGAIN = (("unchecked", 300, 500), ("problem", 1800, 200), ("none", 60, 500))
#: Reasons of a website that is gone: no way of crawling helps it. Split out of "problem" (owner, 2026-12-26)
DEAD_SITE_REASONS = ("dead", "suspended")
#: Leads asked about, and records written, per call
PER_CALL = 1000


def tick(sdk, node: dict) -> dict:
    lead_ids = [lead["id"] for lead in sdk.nodes.coming_in(node["id"], limit=PER_RUN)]
    again = [lead_id for state, older_than, most in SORT_AGAIN
             for lead_id in sdk.nodes.leads_recorded_longest_ago(node["id"], state, older_than, most)]
    to_sort = list(dict.fromkeys(lead_ids + again))
    records, problems, website_ids_to_check, website_ids_to_heal = [], {}, set(), set()
    for start in range(0, len(to_sort), PER_CALL):
        asked_ids = to_sort[start:start + PER_CALL]
        held_of_lead = sdk.crawlfast.lead_websites(asked_ids)
        # a lead advert.cafe did not find is sorted too ("Not crawled"), or it would wait here forever
        held_of_lead.update({lead_id: {"website": None, "found": None} for lead_id in asked_ids
                             if lead_id not in held_of_lead})
        for lead_id, held in held_of_lead.items():
            found = held["found"]
            verdict = verdict_of_website(found)
            if verdict in ("problem", "dead"):
                reason = reason_of_problem(found)
                problems[reason] = problems.get(reason, 0) + 1
                if homepage_file_has_problem(found):
                    website_ids_to_heal.add(found["website_id"])
            if verdict == "unchecked":
                website_ids_to_check.add(found["website_id"])
            records.append({"lead_id": lead_id, "state": OUTPUTS[verdict],
                            "reason": reason_of_verdict(verdict, found, bool(held["website"]))})
    # at least one call a run, even with nothing sorted: advert.cafe saves the outputs again from what comes in now
    at_outputs = {}
    for start in range(0, max(len(records), 1), PER_CALL):
        at_outputs = sdk.nodes.record_leads(node["id"], records[start:start + PER_CALL]).get("at_outputs", at_outputs)
    queued = sdk.crawlfast.check_homepages(sorted(website_ids_to_check)) if website_ids_to_check else {}
    heals = sdk.crawlfast.heal_homepages(sorted(website_ids_to_heal)) if website_ids_to_heal else {}
    return {**{verdict: at_outputs.get(output, 0) for verdict, output in OUTPUTS.items()}, "waited": len(lead_ids),
            "sorted_again": len(again), "problems": problems, "checks_queued": queued.get("queued", 0),
            "heals_queued": heals.get("queued", 0), "again_in": SOON if len(lead_ids) >= PER_RUN else EVERY_MINUTE}


def verdict_of_website(found: dict | None) -> str:
    """The output for crawlfast's answer about one website (None: it has nothing). A problem whose reason is a dead
    site is "dead"."""
    verdict = verdict_by_what_crawlfast_holds(found)
    if verdict == "problem" and reason_is_dead_site(reason_of_problem(found)):
        return "dead"
    return verdict


def reason_is_dead_site(reason: str | None) -> bool:
    """"dead", "dead: http 404", "suspended": True. "http 403", "bot_check", "timeout": False."""
    return (reason or "").split(":")[0].strip() in DEAD_SITE_REASONS


def verdict_by_what_crawlfast_holds(found: dict | None) -> str:
    """The verdict before dead sites are split out of "problem" (the first that holds, as in the table above)."""
    if not found:
        return "none"
    homepage = found.get("homepage") or {}
    goals = found.get("goals") or {}
    if homepage.get("state") == "problem":
        return "problem"
    if (goals.get("site") or {}).get("state") == "achieved":
        return "full"
    if (goals.get("homepage") or {}).get("state") == "achieved":
        return "homepage"
    if homepage.get("state") == "done" and homepage.get("checked"):
        return "full" if (found.get("pages_done") or 0) > 1 else "homepage"
    if any((goal or {}).get("state") == "failed" for goal in goals.values()):
        return "problem"
    if homepage.get("state") == "failed":
        return "problem"
    if found.get("pages_done"):
        return "unchecked"
    if found.get("pages_with_problem") or found.get("pages_failed"):
        return "problem"
    return "none"


def reason_of_verdict(verdict: str, found: dict | None, has_website: bool) -> str:
    """Why the lead is at its output, in a few words, shown in the leads dialog. Example: "bot_check", "dead: http
    404", "homepage crawled, not checked", "crawlfast has nothing of it"."""
    if verdict in ("problem", "dead"):
        return reason_of_problem(found)
    if verdict == "none":
        return "crawlfast has nothing of it" if has_website else "no website"
    if verdict == "unchecked":
        return "pages saved, not checked yet"
    homepage = (found or {}).get("homepage") or {}
    checked = "checked" if homepage.get("checked") else "not checked"
    if verdict == "full":
        return f"whole site, {(found or {}).get('pages_done') or 0} pages, homepage {checked}"
    return f"homepage crawled, {checked}"


def reason_of_problem(found: dict) -> str:
    """The failed goal's reason, the homepage's, or the most often recorded one."""
    homepage = found.get("homepage") or {}
    if homepage.get("state") == "problem" and homepage.get("reason"):
        return homepage["reason"]
    failed = [goal.get("reason") for goal in (found.get("goals") or {}).values() if (goal or {}).get("state") == "failed"]
    if failed and failed[0]:
        return failed[0]
    if homepage.get("reason"):
        return homepage["reason"]
    problems = found.get("problems") or {}
    return max(problems, key=problems.get) if problems else "unknown"


def homepage_file_has_problem(found: dict) -> bool:
    """The homepage check found the saved file itself bad (missing, unreadable, too small, not HTML): a heal reads it
    again or crawls that page again. A bot check or JS shell is the host's answer, and a crawl gets it again."""
    homepage = (found or {}).get("homepage") or {}
    return homepage.get("state") == "problem" and homepage.get("reason") not in (None, "bot_check", "js_shell")


NODE = ExternalNode(SPEC, tick)
