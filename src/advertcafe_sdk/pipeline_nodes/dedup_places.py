"""Dedup places by cid (external). Places in, the same places out once per cid ("Deduped places"). For each place
that comes in, advert.cafe works out what tells it apart (its Google Maps id, its website's domain, its social page,
its phone) and saves those keys with the saved result (sdk.serper.lead_places.key); then the places of the search
terms of what came in (every line into it: Croatia's and Greece's Search group: places) are saved at its outputs, one
item per cid (sdk.nodes.fill_outputs_with_grouped_serper_results). Raw phase: no lead is made, nothing is merged (owner, 2026-12-23: "REMEMBER
WE ARE NOT converting or merging yet to leads"). Its "Deduped places" can go on into another dedup step (owner,
2026-12-24: "maybe i want to pass those to a different dedup step"). No settings: it reads its input (2026-12-24:
Greece connected did not reach its outputs while it read a country setting).

    SPEC        input "places" (items: Search group: places' "Places"), outputs "deduped" and "not_deduped"
    tick(sdk, node)   one run. Example: {"keyed": 1000, "keys": 2840, "no_saved_result": 0, "keyed_late": 0,
                      "places": 3483, "not_deduped": 0, "again_in": 30}

    an item that comes in                                    it does
    -------------------------------------------------------  ----------------------------------------------------
    carries its saved result ("result_id")                    that result keyed; recorded "done"
    has no result_id                                          every saved result of its search term keyed (its
                                                              place is among them); recorded "done"
    its search term has no saved results at all               recorded "failed", "no saved result": not again
    then, every run                                           up to 1,000 results at its "Not deduped yet" keyed
                                                              too: their item was done before, so nothing else
                                                              would ever key them (2027-01-02: 16,311 stood there)
                                                              its places, one per cid, at "Deduped places"; results
                                                              not keyed yet at "Not deduped yet"
    a full run, or results not keyed yet                      looks again in 30 s; else waits for new places

Spends nothing and writes no lead, so it has no switch: it runs once placed.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

#: Places one run takes (advert.cafe keys at most 1,000 per call)
PER_RUN = 1000
#: Seconds until it looks again while full runs keep coming
SOON = 30
#: Its two outputs, as advert.cafe's grouped results fill them: one item per place, one per result not keyed yet
OUTPUTS = {"grouped": "deduped", "not_keyed": "not_deduped"}

SPEC = {
    "key": "ext:dedup_places",
    "title": "Dedup places by cid (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "Each place once, by its Google Maps listing (cid). Makes no lead, merges nothing. Runs outside core.",
    "help": "Connect one or more Search group: places' \"Places\" (Croatia, Greece …): it dedups what comes in. Lutar "
            "found by \"rent a car split\" and \"car hire split\" is one place. Its \"Deduped places\" can go into "
            "another dedup step.",
    "icon": "unique",
    "inputs": [{"key": "places", "label": "Places", "accepts": "item"}],
    "outputs": [
        {"key": "deduped", "label": "Deduped places", "carries": "item",
         "help": "Each place once: every result with the same Google Maps listing (cid) is one place. Two branches "
                 "of a chain (same website, two listings) are two places."},
        {"key": "not_deduped", "label": "Not deduped yet", "carries": "item",
         "help": "Results whose keys are not saved yet: they join a place once they are."},
    ],
}


def tick(sdk, node: dict) -> dict:
    report = key_coming_in(sdk, node, sdk.serper.lead_places)
    full = report.pop("full")
    report["keyed_late"] = key_not_deduped(sdk, node)
    # the places of the search terms of what came in (advert.cafe reads them from the lines into this node)
    answer = sdk.nodes.fill_outputs_with_grouped_serper_results(node["id"], "places", "coming_in", OUTPUTS)
    soon = full or answer["not_keyed"]
    return {**report, "places": answer["grouped"], "not_deduped": answer["not_keyed"],
            **({"again_in": SOON} if soon else {})}


def key_not_deduped(sdk, node: dict) -> int:
    """Keys the first results at the node's own "Not deduped yet", whatever left them there. -> how many."""
    waiting = sdk.nodes.output(node["id"], OUTPUTS["not_keyed"], limit=PER_RUN)["items"]
    ids = [item["data"]["result_id"] for item in waiting]
    return sdk.serper.lead_places.key(ids)["keyed"] if ids else 0


def key_coming_in(sdk, node: dict, table) -> dict:
    """Saves the keys of what came in (``table``: sdk.serper.lead_places, or lead_search for Dedup search).
    -> {"keyed", "keys", "no_saved_result", "full": True when PER_RUN came in}"""
    items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    results, keyed_by = result_ids_of(sdk, items, table)
    no_result = [item["key"] for item in items if item["key"] not in keyed_by]
    report = {"keyed": 0, "keys": 0, "no_saved_result": len(no_result)}
    for start in range(0, len(results), 1000):
        answer = table.key(results[start:start + 1000])
        report["keyed"] += answer["keyed"]
        report["keys"] += answer["keys"]
    done = [item["key"] for item in items if item["key"] in keyed_by]
    for start in range(0, len(done), 1000):
        sdk.nodes.record_items(node["id"], done[start:start + 1000], "done")
    if no_result:
        sdk.nodes.record_items(node["id"], no_result, "failed", "no saved result")
    return {**report, "full": len(items) == PER_RUN}


def result_ids_of(sdk, items: list[dict], table) -> tuple[list[str], set[str]]:
    """The saved results to key for these items, and the keys of the items that had any. An item carrying its result
    ("result_id") gives that one. Any other gives EVERY saved result of its search term (the term is the first part of
    its key, "<term id>:<cid>"): matching by page and position is not safe, a place's rank changes from one search to
    the next, so two items could name one result and another result none (2026-12-23: 3 of 94,839 Croatia items
    carried their result; by page and position 6,839 items keyed 5,480 results)."""
    results, keyed_by, by_term = [], set(), {}
    for item in items:
        data = item["data"] or {}
        if data.get("result_id"):
            results.append(data["result_id"])
            keyed_by.add(item["key"])
            continue
        term_id = data.get("search_term_id") or item["key"].split(":")[0]
        by_term.setdefault(term_id, []).append(item["key"])
    terms = list(by_term)
    for start in range(0, len(terms), 1000):
        for term_id, found in table.found(terms[start:start + 1000]).items():
            ids = [one["result_id"] for one in found if one.get("result_id")]
            if ids:
                results += ids
                keyed_by.update(by_term.get(term_id, []))
    return list(dict.fromkeys(results)), keyed_by


NODE = ExternalNode(SPEC, tick)
