"""Search group: competitor places / competitor search (external). Which search terms of a competitor search group to
search, how many a run and how deep; and what was found for them. Spends nothing itself. Competitor pipelines only.

    SPEC of a kind   settings: Country (or "No country") + Search group, Search terms per run, Pages per term
                     outputs:  "to_run" (the batch, passing "pages"), "remaining", "completed", "results" (items)
    tick(sdk, node, kind)   one run. Example: {"batch": 5, "new": 5, "remaining": 0, "completed": 0,
                            "results": {"terms": 0, "results": 0}, "again_in": 60}

    a run finds                                it does
    -----------------------------------------  ---------------------------------------------------------------
    terms of the batch not searched yet        they stay in "to run"
    the batch searched or given up on          the next terms never handed, in run order, become "to run"
    searched terms not given yet               their saved competitor results added to "results", 500 terms a run

Switched off (the card's switch; placed on): advert.cafe does not run it, as Search group: places.

It knows no other node: what it hands on is a list of terms with their "pages"; what it reads back is advert.cafe's
competitor results (sdk.serper.competitor_places / competitor_search), whoever saved them. Never a lead's results.
"""

from __future__ import annotations

import hashlib

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

#: Searched terms whose results one run adds to "results"
RESULT_TERMS_PER_RUN = 500
#: Seconds until it looks again: soon while a batch is out or results are still to give, else a few minutes
SOON = 60
LOOK_AGAIN = 300

KIND_NAMES = {"places": "Google Places", "search": "Google Search"}


def spec_for(kind: str) -> dict:
    return {
        "key": f"ext:search_group_competitor_{kind}",
        "title": f"Search group: competitor {kind} (SDK)",
        "scope": COMPETITORS,
        "category": categories.SEARCH,
        "about": f"Which {KIND_NAMES[kind]} terms of a competitor search group to search, how many and how deep; and "
                 "what was found for them. Spends nothing itself.",
        "help": "Switch it off to stop this country or search group. The batch already sent is still searched; its "
                "results wait here until you switch it on again.",
        "icon": "search_group_serper_results",
        "has_switch": True,
        "inputs": [],
        "outputs": [
            {"key": "to_run", "label": "Search terms to run now", "carries": "search_term", "passes": ["pages"],
             "help": "The batch to search now, in the group's order, with its pages per term."},
            {"key": "remaining", "label": "Search terms remaining", "carries": "search_term",
             "help": "Not searched and not in the batch: a later batch, or the search gave up on it."},
            {"key": "completed", "label": "Search terms completed", "carries": "search_term",
             "help": "Searched, now or before."},
            {"key": "results", "label": "Competitor results", "carries": "item",
             "help": "Everything the group's searches found, as it came: one per term and result, no dedup."},
        ],
        "total": "sum",  # to run now + remaining + completed = every term of the group
        "settings": [
            {"key": "country", "label": "Country", "options_from": f"search_groups.{kind}.country"},
            {"key": "search_group", "label": "Search group", "options_from": f"search_groups.{kind}.group",
             "within": "country", "kind": kind},
            {"key": "per_run", "label": "Search terms per run", "default": "5",
             "options": [{"value": "5", "label": "5 per run"}, {"value": "25", "label": "25 per run"},
                         {"value": "100", "label": "100 per run"}]},
            {"key": "pages", "label": "Pages per term", "default": "1",
             "options": [{"value": "1", "label": "1 page"}, {"value": "3", "label": "3 pages"},
                         {"value": "5", "label": "5 pages"}, {"value": "10", "label": "10 pages"}]},
        ],
    }


def tick(sdk, node: dict, kind: str) -> dict:
    node_id = node["id"]
    group = {"kind": kind, "country": node["settings"].get("country"),
             "search_group": node["settings"].get("search_group")}
    batch, new_term_ids = next_batch(sdk, node_id, group, int(node["settings"].get("per_run") or 5))
    remaining = sdk.nodes.fill_terms(node_id, "remaining", {**group, "state": "to_run"}, except_outputs=["to_run"])
    completed = sdk.nodes.fill_terms(node_id, "completed", {**group, "state": "completed"}, except_outputs=["to_run"])
    terms_to_give = sdk.search_terms.find("completed", limit=RESULT_TERMS_PER_RUN,
                                          not_recorded={"node_id": node_id, "states": ["placed"]}, **group)
    given = give_results(sdk, node_id, terms_to_give["ids"], kind)
    return {"batch": len(batch), "new": len(new_term_ids), "remaining": remaining["count"],
            "completed": completed["count"], "results": given,
            "again_in": SOON if batch or terms_to_give["more"] else LOOK_AGAIN}


def next_batch(sdk, node_id: str, group: dict, per_run: int) -> tuple[list[str], list[str]]:
    """(the terms in "to run" now, the ones new in it). One batch at a time: the next comes when every term of this
    one is searched or given up on; a term handed once is never handed again."""
    batch = [item["key"] for item in sdk.nodes.read_all(node_id, "to_run")]
    if batch:
        given_up = set(sdk.nodes.fed_terms(node_id, "to_run", "failed"))
        not_searched = sdk.search_terms.find("to_run", ids=batch, limit=len(batch), **group)["ids"]
        if any(term_id not in given_up for term_id in not_searched):
            return batch, []
    new_term_ids = sdk.search_terms.find("to_run", limit=per_run,
                                         not_recorded={"node_id": node_id, "states": ["handed"]}, **group)["ids"]
    if new_term_ids:
        sdk.nodes.record_terms(node_id, new_term_ids, "handed")
    if new_term_ids != batch:
        sdk.nodes.replace_terms(node_id, "to_run", new_term_ids)
    return new_term_ids, new_term_ids


def give_results(sdk, node_id: str, term_ids: list[str], kind: str) -> dict:
    """The saved competitor results of these searched terms, added to "results"; each term then recorded "placed"."""
    if not term_ids:
        return {"terms": 0, "results": 0}
    results_of_term = competitor_results(sdk, kind).found(term_ids)
    items = [{"key": item_key(term_id, found), "data": {**found, "search_term_id": term_id}}
             for term_id in term_ids for found in results_of_term.get(term_id) or []]
    for start in range(0, len(items), 1000):
        sdk.nodes.add_items(node_id, "results", items[start:start + 1000])
    sdk.nodes.record_terms(node_id, term_ids, "placed")
    return {"terms": len(term_ids), "results": len(items)}


def competitor_results(sdk, kind: str):
    return sdk.serper.competitor_places if kind == "places" else sdk.serper.competitor_search


def item_key(term_id: str, found: dict) -> str:
    """One per term and result: the same site found by two terms is two items. A key holds 255 characters."""
    name = found.get("cid") or found.get("link") or f"p{found.get('page')}-{found.get('position')}"
    key = f"{term_id}:{name}"
    return key if len(key) <= 255 else f"{term_id}:link-{hashlib.sha256(name.encode()).hexdigest()}"


def node_for(kind: str) -> ExternalNode:
    return ExternalNode(spec_for(kind), lambda sdk, placed: tick(sdk, placed, kind))
