"""Serper: competitor places / competitor search (external). Searches the search terms it is given through the Serper
service, as deep as each says ("with": {"pages": "3"}), and saves what came back as it came to advert.cafe's competitor
results (sdk.serper.competitor_places / competitor_search). Competitor pipelines only. Spends: off until switched on.

    a run finds                                it does
    -----------------------------------------  ---------------------------------------------------------------
    switched off                               nothing
    terms "sent" (on the way at the service)   done -> results saved, term "done"; failed or unknown -> "failed"
    Serper has no credits left                 sends nothing and switches itself off (serper_credits.py)
    terms at its input                         sends up to SEND_PER_RUN, term "sent"
    a term with no country                     searched with no country: a competitor may be anywhere
    a term whose country has no Google code    "failed" without sending: it asked for one country, not the world
    no "pages" given                           1 page, never more

Never pays twice: advert.cafe hands it no term already searched for this kind, by anyone ("skips_searched"), and the
service refuses a key it already has. It knows no other node.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes.serper_credits import why_serper_cannot_search
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

#: Terms sent in one run
SEND_PER_RUN = 25
#: Seconds until the next run while something is on the way or waiting
SOON = 60

KIND_NAMES = {"places": "Google Places", "search": "Google Search"}


def spec_for(kind: str) -> dict:
    return {
        "key": f"ext:serper_competitor_{kind}",
        "title": f"Serper: competitor {kind} (SDK)",
        "scope": COMPETITORS,
        "category": categories.SEARCH,
        "about": f"Searches the search terms it is given on {KIND_NAMES[kind]}, with or without a country, and saves "
                 "what came back as competitor results. Decides nothing.",
        "asks_first": True,
        "inputs": [{"key": "terms", "label": "Search terms", "accepts": "search_term", "skips_searched": kind}],
        "outputs": [],
    }


def tick(sdk, serper, node: dict, callback_url: str, kind: str) -> dict:
    if not node["enabled"]:
        return {"skipped": "switched off"}
    collected = collect_results(sdk, serper, node["id"], kind)
    terms = sdk.nodes.coming_in(node["id"], limit=SEND_PER_RUN)
    refused = why_serper_cannot_search(serper) if terms or collected["waiting"] else None
    if refused:
        return {"collected": collected, "switched_off": refused}
    sent = send_terms(sdk, serper, node["id"], terms, callback_url, kind)
    busy = collected["waiting"] or sent["sent"] or len(terms) == SEND_PER_RUN
    return {"collected": collected, "sent": sent, **({"again_in": SOON} if busy else {})}


def collect_results(sdk, serper, node_id: str, kind: str) -> dict:
    """Asks the service about each term on the way; what finished is saved."""
    counts = {"done": 0, "failed": 0, "waiting": 0, "results": 0}
    for term_id in sdk.nodes.terms(node_id, "sent")["ids"]:
        work = serper.works.by_key(work_key(term_id, kind))
        state = (work or {}).get("state")
        if state == "done":
            results = ((work.get("result") or {}).get("results")) or []
            competitor_results(sdk, kind).save(term_id, results)
            sdk.nodes.record_terms(node_id, [term_id], "done")
            counts["done"] += 1
            counts["results"] += len(results)
        elif work is None or state == "failed":
            sdk.nodes.record_terms(node_id, [term_id], "failed")
            counts["failed"] += 1
        else:
            counts["waiting"] += 1
    return counts


def send_terms(sdk, serper, node_id: str, terms: list[dict], callback_url: str, kind: str) -> dict:
    """One batch to the service; each term then recorded "sent", or "failed"."""
    from serper_sdk import SerperServiceError

    failed = [term["id"] for term in terms if term.get("country") and not term.get("gl")]
    works = [{"key": work_key(term["id"], kind), "input": search_input(term),
              "metadata": {"term_id": term["id"], "node_id": node_id, "query": term["query_sent"],
                           "runner": "advertcafe-sdk-python pipeline_nodes"}}
             for term in terms if term["id"] not in failed]
    sent = []
    if works:
        try:
            receipt = serper.batches.create(kind, works, user_id=sdk.client_id, callback_url=callback_url)
        except SerperServiceError as error:
            if not (isinstance(error.detail, dict) and error.detail.get("refused")):
                raise
            receipt = {"refused": error.detail["refused"]}
        reason_of_key = {refused["key"]: refused.get("reason") for refused in receipt.get("refused") or []}
        for work in works:
            # already_submitted: sent before; its result is read like any other
            accepted = reason_of_key.get(work["key"]) in (None, "already_submitted")
            (sent if accepted else failed).append(work["metadata"]["term_id"])
    if sent:
        sdk.nodes.record_terms(node_id, sent, "sent")
    if failed:
        sdk.nodes.record_terms(node_id, failed, "failed")
    return {"sent": len(sent), "failed": len(failed)}


def search_input(term: dict) -> dict:
    """{"q": "bug reporting tool", "pages": 1}, and "gl": "gr" when the term has a country."""
    asked = {"q": term["query_sent"], "pages": pages_of(term)}
    return {**asked, "gl": term["gl"]} if term.get("gl") else asked


def pages_of(term: dict) -> int:
    try:
        return max(1, int((term.get("with") or {}).get("pages") or 1))
    except (TypeError, ValueError):
        return 1


def work_key(term_id: str, kind: str) -> str:
    """The term's key at the service, one per term and kind whoever sends it: it is refused a second time."""
    return f"ext-term-{term_id}:{kind}"


def competitor_results(sdk, kind: str):
    return sdk.serper.competitor_places if kind == "places" else sdk.serper.competitor_search


def node(serper, callback_url: str, kind: str) -> ExternalNode:
    return ExternalNode(spec_for(kind), lambda sdk, placed: tick(sdk, serper, placed, callback_url, kind))
