"""Search group: deduped places (external). The places a Places search group found, each place once: what "Dedup
places" keyed, grouped by advert.cafe into one item per place, and the results it has not keyed yet. Raw phase: no
lead is made, nothing is merged (owner, 2026-12-23).

    SPEC        settings: Country + Search group (as Search group: places)
                outputs:  "deduped" (one item per place), "not_deduped" (one per result not keyed yet)
    tick(sdk, node)   one run. Example: {"places": 18170, "not_deduped": 12, "results": 94839,
                      "if_any_key_joins": 17611, "added": 140, "removed": 152, "again_in": 60}

    one place is                                         so
    ---------------------------------------------------  -----------------------------------------------------------
    every result with the same Maps listing (cid)        Lutar found by 3 terms: 1 item, "same_place": 3
    a result without a cid sharing a key (website,       it joins that listing's place
    phone, social page) with one listing
    two listings sharing a website or phone              two places: a chain's branches (enterprise.hr Split city,
                                                         Split airport) stay apart, as in the lead merge

"Deduped places" + "Not deduped yet" is at most the group's Places count (Search group: places' "Places"), less as
soon as a place was found twice. "if_any_key_joins": how many places there would be if a shared website or phone
joined listings too (only reported, for comparing).
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

#: Seconds until it looks again: soon while results still wait to be keyed, else every few minutes
SOON = 60
LOOK_AGAIN = 300
#: Its two outputs, as advert.cafe's grouped results fill them
OUTPUTS = {"grouped": "deduped", "not_keyed": "not_deduped"}


def chosen_groups(settings: dict) -> dict:
    """The node's Country and Search group settings, as advert.cafe's terms filter."""
    return {key: settings[key] for key in ("country", "search_group") if settings.get(key)}

SPEC = {
    "key": "ext:search_group_deduped_places",
    "title": "Search group: deduped places (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "The places a Places search group found, each place once. Makes no lead, merges nothing. Runs outside "
             "core.",
    "help": "Works from what \"Dedup places\" saved. A place found by several search terms counts once, e.g. Lutar "
            "found by \"rent a car split\" and \"car hire split\".",
    "icon": "search_group_serper_results",
    "inputs": [],
    "outputs": [
        {"key": "deduped", "label": "Deduped places", "carries": "item",
         "help": "Each place once: every result with the same Google Maps listing is one place. Two branches of a "
                 "chain (same website, two listings) are two places."},
        {"key": "not_deduped", "label": "Not deduped yet", "carries": "item",
         "help": "Results Dedup places has not reached yet: they join a place once it has."},
    ],
    "settings": [
        # filled per client by advert.cafe (core: lib/pipelines/option_sources.py), as Search group: places
        {"key": "country", "label": "Country", "options_from": "search_groups.places.country"},
        {"key": "search_group", "label": "Search group", "options_from": "search_groups.places.group",
         "within": "country", "kind": "places"},
    ],
}


def tick(sdk, node: dict) -> dict:
    settings = node["settings"] or {}
    if not settings.get("search_group") and not settings.get("country"):
        return {"skipped": "no country or search group chosen"}
    answer = sdk.nodes.fill_outputs_with_grouped_serper_results(node["id"], "places", chosen_groups(settings), OUTPUTS)
    return {**answer, "again_in": SOON if answer["not_keyed"] else LOOK_AGAIN}


NODE = ExternalNode(SPEC, tick)
