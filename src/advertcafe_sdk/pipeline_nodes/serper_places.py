"""Serper: places (external). A job: searches on Google Places, through the Serper service (serper-sdk-python),
exactly the search terms it is given, as deep as each says ("with": {"pages": "5"}), and saves what came back to
advert.cafe as it came (sdk.serper.lead_places / lead_search .save: no dedup, no lead). No settings and no outputs: what to search,
how many and how deep is decided by the node before it (Search group: places).

    SPEC        one search-term input; asks first (it spends)
    tick(sdk, serper, node, callback_url)   one run, below
    node(serper)                            SPEC + tick, for NodeRuntime

    a run finds                                 it does
    ------------------------------------------  ---------------------------------------------------------------
    switched off                                nothing
    terms "sent" (on the way at the service)    asks the service for each: done -> its results saved to
                                                advert.cafe, term "done"; failed / unknown -> "failed";
                                                still running -> waits
    Serper has no credits left                  sends nothing and switches itself off (serper_credits.py)
    terms at its input                          sends up to SEND_PER_RUN, each "pages" deep, term "sent"
    a term with no country code (gl)            "failed" without sending: never search the whole world
    a term with no "pages" given                1 page (the cheapest), never more

Zero risk of paying twice: advert.cafe never hands it a term already searched for places, by anyone (its input's
"skips_searched"); a term it recorded never comes in again; and the service refuses a key it already has.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes.serper_credits import why_serper_cannot_search
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

KIND = "places"
#: Where, on the advert.cafe the node works for, the service posts when a batch finishes. The service requires one;
#: this node never waits for it (it asks), so a core the service cannot reach (a laptop) costs nothing
CALLBACK_PATH = "/api/v1/webhooks/serper"


def callback_url_of(api_url: str) -> str:
    """The callback on the advert.cafe this worker works for: never another one (no production address here)."""
    return api_url.rstrip("/") + CALLBACK_PATH
#: Terms sent in one run
SEND_PER_RUN = 25
#: Seconds until the next run while something is on the way or waiting
SOON = 60



#: Per kind: what the service calls it, and the words on the card
KINDS = {"places": "Google Places", "search": "Google Search"}


def spec_for(kind: str) -> dict:
    return {
        "key": f"ext:serper_{kind}",
        "title": f"Serper: {kind} (SDK)",
        "scope": LEADS,
        "category": categories.SEARCH,
        "about": f"Searches the search terms it is given on {KINDS[kind]} (our Serper service), as deep as each says, "
                 "and saves what came back to advert.cafe, as it came. Decides nothing. Runs outside core.",
        "asks_first": True,
        "inputs": [{"key": "terms", "label": "Search terms", "accepts": "search_term", "skips_searched": kind}],
        "outputs": [],
    }


def work_key(term_id: str, kind: str = KIND) -> str:
    """The term's key at the service: it refuses a key it already has, so a retry never pays twice."""
    return f"ext-term-{term_id}:{kind}"


def tick(sdk, serper, node: dict, callback_url: str, kind: str = KIND) -> dict:
    if not node["enabled"]:
        return {"skipped": "switched off"}
    collected = collect(sdk, serper, node, kind)
    terms = sdk.nodes.coming_in(node["id"], limit=SEND_PER_RUN)
    refused = why_serper_cannot_search(serper) if terms or collected["waiting"] else None
    if refused:
        return {"collected": collected, "switched_off": refused}
    sent = send(sdk, serper, node, terms, callback_url, kind)
    busy = collected["waiting"] or sent["sent"] or len(terms) == SEND_PER_RUN
    return {"collected": collected, "sent": sent, **({"again_in": SOON} if busy else {})}


def collect(sdk, serper, node: dict, kind: str = KIND) -> dict:
    """The terms on the way: ask the service about each; what finished is saved to advert.cafe."""
    counts = {"done": 0, "failed": 0, "waiting": 0, "results": 0}
    for term_id in sdk.nodes.terms(node["id"], "sent")["ids"]:
        work = serper.works.by_key(work_key(term_id, kind))
        state = (work or {}).get("state")
        if state == "done":
            results = ((work.get("result") or {}).get("results")) or []
            results_table(sdk, kind).save(term_id, results)
            sdk.nodes.record_terms(node["id"], [term_id], "done")
            counts["done"] += 1
            counts["results"] += len(results)
        elif work is None or state == "failed":
            sdk.nodes.record_terms(node["id"], [term_id], "failed")
            counts["failed"] += 1
        else:
            counts["waiting"] += 1
    return counts


def send(sdk, serper, node: dict, terms: list[dict], callback_url: str, kind: str = KIND) -> dict:
    """One batch to the service; each term recorded "sent" (or "failed": no country code, or refused)."""
    from serper_sdk import SerperServiceError

    no_country = [term["id"] for term in terms if not term.get("gl")]
    if no_country:
        sdk.nodes.record_terms(node["id"], no_country, "failed")
    items = [{"key": work_key(term["id"], kind),
              "input": {"q": term["query_sent"], "gl": term["gl"], "pages": pages_of(term)},
              "metadata": {"term_id": term["id"], "node_id": node["id"], "query": term["query_sent"],
                           "runner": "advertcafe-sdk-python pipeline_nodes"}}
             for term in terms if term.get("gl")]
    if not items:
        return {"sent": 0, "failed": len(no_country)}
    try:
        receipt = serper.batches.create(kind, items, user_id=sdk.client_id, callback_url=callback_url)
    except SerperServiceError as error:
        if not (isinstance(error.detail, dict) and error.detail.get("refused")):
            raise
        receipt = {"refused": error.detail["refused"]}
    refused = {one["key"]: one.get("reason") for one in receipt.get("refused") or []}
    sent, failed = [], []
    for item in items:
        reason = refused.get(item["key"])
        # already_submitted: sent before; its result is read like any other
        (sent if reason in (None, "already_submitted") else failed).append(item["metadata"]["term_id"])
    if sent:
        sdk.nodes.record_terms(node["id"], sent, "sent")
    if failed:
        sdk.nodes.record_terms(node["id"], failed, "failed")
    return {"sent": len(sent), "failed": len(failed) + len(no_country)}


def results_table(sdk, kind: str):
    """Where a lead search's results are saved in advert.cafe: sdk.serper.lead_places or sdk.serper.lead_search."""
    return sdk.serper.lead_places if kind == "places" else sdk.serper.lead_search


def pages_of(term: dict) -> int:
    """As deep as the node before it says; nothing said: 1 page, never more."""
    try:
        return max(1, int((term.get("with") or {}).get("pages") or 1))
    except (TypeError, ValueError):
        return 1


def node(serper, callback_url: str, kind: str = KIND) -> ExternalNode:
    """Serper: <kind> (SDK) for NodeRuntime, searching through ``serper`` (serper_sdk.SerperService): "places" or
    "search". ``callback_url``: usually callback_url_of(the advert.cafe api_url the runtime works for)."""
    return ExternalNode(spec_for(kind), lambda sdk, placed: tick(sdk, serper, placed, callback_url, kind))


SPEC = spec_for(KIND)
