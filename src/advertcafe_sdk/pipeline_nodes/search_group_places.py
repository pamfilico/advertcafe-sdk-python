"""Search group: places (external). Decides everything about searching a Places search group: which terms, how many
per run, how many in all, how deep. Gives the next batch to search, and the places found for the group's terms.
Spends nothing itself.

    SPEC        settings: Country + Search group, Search terms per run, Pages per term
                outputs:  "to_run" (now: the batch, each passing "pages"), "remaining", "completed" (search terms;
                          the three add up to the group), "places" (items)
    tick(sdk, node)   one run. Example: {"batch": 25, "new": 25, "remaining": 8317, "completed": 2088,
                      "places": {"terms": 25, "places": 285}, "took_ms": 900, "again_in": 60}. The node decides;
                      advert.cafe finds terms (sdk.search_terms.find) and fills outputs by filter (sdk.nodes.fill_terms)
    NODE        SPEC + tick, for NodeRuntime

    a run finds                                      it does
    -----------------------------------------------  ---------------------------------------------------------
    terms handed before, not searched yet            they stay in "to run" (the batch is not done)
    room in the batch (fewer than per run out)       the next terms never searched, in run order, join "to run"
    every term of the group searched                 "to run" is empty
    the group's searched terms not given yet         their places (as the search returned them, read back from
                                                     advert.cafe) added to "places", up to 500 terms a run
    Pages per term changed                           "to run" passes the new value; advert.cafe makes the next
                                                     node due

Switched off (the card's switch; placed on): advert.cafe does not run it. No new batch goes out and no finds are
passed on; the batch already out is still searched, and its finds are passed on once it is on again.

The node after "to run" (Serper: places) knows only what it is given: the terms and their "pages". It never decides
what to search. advert.cafe also never hands it a term searched before (zero risk of paying twice).
"""

from __future__ import annotations

import hashlib
import time

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

KIND = "places"
#: Searched terms whose places one run adds to "places"
PLACES_TERMS_PER_RUN = 500
#: Seconds until it looks again: soon while a batch is out or places are still to give, else a few minutes
SOON = 60
LOOK_AGAIN = 300

#: Per kind: its words, the output its finds go to, and the core node whose icon it borrows
KINDS = {
    "places": {"name": "Places", "found": "places", "found_label": "Places", "icon": "search_group_serper_results",
               "found_help": "Every place the group's searches found, as they came: one per term and place, no dedup."},
    "search": {"name": "Google Search", "found": "results", "found_label": "Search results",
               "icon": "search_group_serper_results",
               "found_help": "Every Google result the group's searches found, as they came: one per term and result, "
                             "no dedup."},
}


def spec_for(kind: str) -> dict:
    words = KINDS[kind]
    return {
    "key": f"ext:search_group_{kind}",
    "title": f"Search group: {kind} (SDK)",
    "scope": LEADS,
    "category": categories.SEARCH,
    "about": f"Which {words['name']} search terms to search, how many and how deep; and what was found for them. "
             "Spends nothing itself. Runs outside core.",
    "help": "Switch it off to stop this country or search group. The batch already sent is still searched; its "
            "results wait here until you switch it on again.",
    "icon": words["icon"],
    "has_switch": True,  # no "enabled" check in tick: switched off, advert.cafe does not run it
    "inputs": [],
    "outputs": [
        {"key": "to_run", "label": "Search terms to run now", "carries": "search_term", "passes": ["pages"],
         "help": "The batch to search now: never searched, in the group's order, with its pages per term."},
        {"key": "remaining", "label": "Search terms remaining", "carries": "search_term",
         "help": "Never searched and not in the batch yet: they come in later batches, in this order. A term the "
                 "search gave up on (e.g. no country) leaves the batch and waits here."},
        {"key": "completed", "label": "Search terms completed", "carries": "search_term",
         "help": "Searched, by this node's batches or before."},
        {"key": words["found"], "label": words["found_label"], "carries": "item", "help": words["found_help"]},
    ],
    # to run now + remaining + completed = every term of the group: the card's total
    "total": "sum",
    "settings": [
        # filled per client by advert.cafe from the sources it names (core: lib/pipelines/option_sources.py)
        {"key": "country", "label": "Country", "options_from": f"search_groups.{kind}.country"},
        {"key": "search_group", "label": "Search group", "options_from": f"search_groups.{kind}.group",
         "within": "country", "kind": kind},
        {"key": "per_run", "label": "Search terms per run", "default": "25",
         "options": [{"value": "5", "label": "5 per run"}, {"value": "25", "label": "25 per run"},
                     {"value": "100", "label": "100 per run"}]},
        {"key": "pages", "label": "Pages per term", "default": "5",
         "options": [{"value": "1", "label": "1 page"}, {"value": "3", "label": "3 pages"},
                     {"value": "5", "label": "5 pages"}, {"value": "10", "label": "10 pages"},
                     {"value": "20", "label": "20 pages"}]},
    ],
    }


SPEC = spec_for(KIND)

#: Which of this node's outputs gets what
OUTPUTS = {"now": "to_run", "remaining": "remaining", "completed": "completed"}


def tick(sdk, node: dict, kind: str = KIND) -> dict:
    """One run. The node decides; advert.cafe only finds terms and fills outputs by filter, so no whole group's ids
    travel (Croatia: 10,430). A run moves at most per_run + PLACES_TERMS_PER_RUN ids."""
    started = time.monotonic()
    node_id = node["id"]
    per_run = int(node["settings"].get("per_run") or 25)
    group = {"kind": kind, "country": node["settings"].get("country"),
             "search_group": node["settings"].get("search_group")}
    batch = [item["key"] for item in sdk.nodes.read_all(node_id, OUTPUTS["now"])]
    new = []
    # One batch at a time: it stays until every term in it is searched or given up on (Serper: "failed", e.g. no
    # country code), then the next per_run never handed, in run order. A failed term leaves the batch and waits in
    # "remaining", never handed again
    failed = set(sdk.nodes.fed_terms(node_id, OUTPUTS["now"], "failed")) if batch else set()
    still_to_run = sdk.search_terms.find("to_run", ids=batch, limit=max(len(batch), 1), **group)["ids"] if batch else []
    if not [term_id for term_id in still_to_run if term_id not in failed]:
        new = sdk.search_terms.find("to_run", limit=per_run, not_recorded={"node_id": node_id, "states": ["handed"]},
                                    **group)["ids"]
        if new:
            sdk.nodes.record_terms(node_id, new, "handed")
        if new != batch:
            sdk.nodes.replace_terms(node_id, OUTPUTS["now"], new)
        batch = new
    # The rest, filled by advert.cafe; a term is counted once: the batch's terms are only in "to run"
    remaining = sdk.nodes.fill_terms(node_id, OUTPUTS["remaining"], {**group, "state": "to_run"},
                                     except_outputs=[OUTPUTS["now"]])
    completed = sdk.nodes.fill_terms(node_id, OUTPUTS["completed"], {**group, "state": "completed"},
                                     except_outputs=[OUTPUTS["now"]])
    to_give = sdk.search_terms.find("completed", limit=PLACES_TERMS_PER_RUN,
                                    not_recorded={"node_id": node_id, "states": ["placed", "reused"]}, **group)
    # Searched before this node handed them ("reused") or by its own batches ("placed"): asked about these ids only
    before = set(sdk.search_terms.find("completed", ids=to_give["ids"], limit=len(to_give["ids"]),
                                       not_recorded={"node_id": node_id, "states": ["handed"]}, **group)["ids"]
                 if to_give["ids"] else [])
    places = give_places(sdk, node, [term_id for term_id in to_give["ids"] if term_id not in before],
                         [term_id for term_id in to_give["ids"] if term_id in before], kind=kind)
    busy = batch or to_give["more"]
    return {"batch": len(batch), "new": len(new), "remaining": remaining["count"], "completed": completed["count"],
            KINDS[kind]["found"]: places, "took_ms": round((time.monotonic() - started) * 1000),
            "again_in": SOON if busy else LOOK_AGAIN}


def give_places(sdk, node: dict, handed: list[str], before: list[str], kind: str = KIND) -> dict:
    """What the searched terms not given yet found (places, or Google results), added to its found output; each term
    then recorded "placed" (this node handed it) or "reused" (searched before this node).

    Each item carries the saved result it came from: "result_id" (its row in advert.cafe's lead places / lead search
    results) and "dedup_key", what a dedup step groups by (None for a Google redirect: never deduped). A result read
    from a lead (searched before results were saved as they came) has neither: both None."""
    terms = handed + before
    counts = {"terms": len(terms), "places": 0}
    if not terms:
        return counts
    found = sdk.search_terms.found(terms, kind=kind)
    items = []
    for term_id in terms:
        for place in (found.get(term_id) or {}).get("places") or []:
            raw = {"result_id": place.get("result_id"), "dedup_key": place.get("dedup_key")}
            items.append({"key": item_key(term_id, place), "data": {**place, **raw, "search_term_id": term_id}})
    for start in range(0, len(items), 1000):
        sdk.nodes.add_items(node["id"], KINDS[kind]["found"], items[start:start + 1000])
    if handed:
        sdk.nodes.record_terms(node["id"], handed, "placed")
    if before:
        sdk.nodes.record_terms(node["id"], before, "reused")
    counts["places"] = len(items)
    return counts


def item_key(term_id: str, place: dict) -> str:
    """One per term and place: the same place found by two terms is two items (no dedup)."""
    if place.get("cid"):
        return f"{term_id}:{place['cid']}"
    if place.get("link"):  # a Google Search result; a link too long for a key (255) by its hash (2026-12-21)
        key = f"{term_id}:{place['link']}"
        return key if len(key) <= 255 else f"{term_id}:link-{hashlib.sha256(place['link'].encode()).hexdigest()}"
    if place.get("lead_id"):
        return f"{term_id}:lead-{place['lead_id']}"
    return f"{term_id}:p{place.get('page')}-{place.get('position')}"


def node_for(kind: str) -> ExternalNode:
    """Search group: <kind> (SDK) for NodeRuntime: "places" (Google Places) or "search" (Google Search)."""
    return ExternalNode(spec_for(kind), lambda sdk, placed: tick(sdk, placed, kind=kind))


NODE = node_for(KIND)
