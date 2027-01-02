"""Crawl problems (SDK) (external): why crawlfast could not get each lead's website, one output per kind of problem.
Connect Crawled already? → "Crawled, with problems". Reads only: nothing is crawled and no lead is changed, so it has
no switch: it runs once placed.

    SPEC              input "leads", outputs bot_check, js_shell, blocked, server_error, no_answer, not_found,
                      nothing_saved, other, no_problem
    tick(sdk, node)   one run. Example: {"bot_check": 14, "js_shell": 6, "blocked": 6, "server_error": 13, …,
                      "waited": 54, "sorted_again": 0, "again_in": 60}

Each lead is saved with crawlfast's reason ("http 503"): the leads dialog counts and filters them, and its Details
button shows crawlfast's record of the website. advert.cafe does the work: sdk.nodes.sort_by_crawl_problem.

Why (owner, 2026-12-27: "CREATE A NODE THAT BREAKS DOWN THE PROBLEMS"): "Crawled, with problems" was one number.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Leads per run (one crawlfast call), and seconds until it looks again
PER_RUN = 1000
SOON = 30
EVERY_MINUTE = 60


def output_of_problem(key: str, label: str, help: str) -> dict:
    return {"key": key, "label": label, "carries": "lead", "has_reason": True, "help": help}


SPEC = {
    "key": "ext:crawl_problems",
    "title": "Crawl problems (SDK)",
    "scope": LEADS,
    "category": categories.WEBSITE,
    "about": "Why crawlfast could not get the lead's website, one output per kind of problem. Reads only.",
    "help": "Connect Crawled already? → \"Crawled, with problems\". Each lead is looked up in crawlfast again and put at "
            "the kind of its problem, with crawlfast's reason, for example \"http 503\".\n\nA bot check or an empty "
            "JavaScript page wants a browser or a home address; a server error or no answer, a day's wait; refused, "
            "not found or nothing saved, usually nothing. A lead crawlfast has got since moves to \"No problem now\" "
            "within 30 minutes.",
    "icon": "crawl",
    # every lead goes to exactly one output, so the card's total is their sum
    "total": "sum",
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    # The leads dialog: a Details button with crawlfast's record of the website (core)
    "lead_details_from": "crawlfast.website",
    "outputs": [
        output_of_problem("bot_check", "Bot check", "The site answered with a bot check or a captcha, not its page."),
        output_of_problem("js_shell", "Empty JavaScript page", "The page is built in the browser: without one, only "
                          "a splash came back."),
        output_of_problem("blocked", "Refused or blocked", "The site refused the crawler: 403, 401, 429 or no "
                          "connection allowed."),
        output_of_problem("server_error", "Server error", "The site's server failed: HTTP 500 to 599."),
        output_of_problem("no_answer", "Did not answer", "Timed out, or the name or certificate did not work."),
        output_of_problem("not_found", "Page not found", "404 or 410, or the site is dead or suspended."),
        output_of_problem("nothing_saved", "Nothing saved", "Crawlfast has no page of it, or its file is missing."),
        output_of_problem("other", "Other problem", "Any other reason, for example \"unknown\"."),
        output_of_problem("no_problem", "No problem now", "Crawlfast has got the site since: it is no problem now."),
    ],
    "settings": [],
}
#: core's kinds -> this node's output keys (the same names)
OUTPUTS = {output["key"]: output["key"] for output in SPEC["outputs"]}


def tick(sdk, node: dict) -> dict:
    done = sdk.nodes.sort_by_crawl_problem(node["id"], OUTPUTS, PER_RUN)
    done["again_in"] = SOON if done.get("waited", 0) >= PER_RUN else EVERY_MINUTE
    return done


NODE = ExternalNode(SPEC, tick)
