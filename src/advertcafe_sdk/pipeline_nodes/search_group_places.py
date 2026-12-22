"""Search group: places (external). Decides everything about searching a Places search group: which terms, how many
per run, how many in all, how deep. Gives the next batch to search, and the places found for the group's terms.
Spends nothing itself.

    SPEC        settings: Country + Search group, Search terms per run, Pages per term
                outputs:  "to_run" (now: the batch, each passing "pages"), "remaining", "completed" (search terms;
                          the three add up to the group), "places" (items)
    tick(sdk, node)   one run. Example: {"batch": 25, "new": 25, "remaining": 8317, "completed": 2088,
                      "places": {"terms": 25, "places": 285}, "again_in": 60}. advert.cafe splits the group
                      (sdk.nodes.search_group_batch); the node decides how many and where each part goes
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

The node after "to run" (Serper: places) knows only what it is given: the terms and their "pages". It never decides
what to search. advert.cafe also never hands it a term searched before (zero risk of paying twice).
"""

from __future__ import annotations

import hashlib

from advertcafe_sdk.node_runtime import ExternalNode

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
    "about": f"Which {words['name']} search terms to search, how many and how deep; and what was found for them. "
             "Spends nothing itself. Runs outside core.",
    "icon": words["icon"],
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

#: Which of this node's outputs gets what, when advert.cafe splits the group
OUTPUTS = {"now": "to_run", "remaining": "remaining", "completed": "completed"}


def tick(sdk, node: dict, kind: str = KIND) -> dict:
    per_run = int(node["settings"].get("per_run") or 25)
    # advert.cafe splits the group next to its data (the group comes from this node's own settings): no term ids of
    # the whole group travel; only the searched ones whose finds are still to give, at most PLACES_TERMS_PER_RUN
    split = sdk.nodes.search_group_batch(node["id"], kind=kind, per_run=per_run, outputs=OUTPUTS,
                                         give_at_most=PLACES_TERMS_PER_RUN)
    places = give_places(sdk, node, split["to_give"]["handed"], split["to_give"]["before"], kind=kind)
    busy = split["now"] or split["more_to_give"]
    return {"batch": split["now"], "new": split["new"], "remaining": split["remaining"],
            "completed": split["completed"], KINDS[kind]["found"]: places, "again_in": SOON if busy else LOOK_AGAIN}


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
