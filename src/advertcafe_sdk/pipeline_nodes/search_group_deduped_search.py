"""Search group: deduped search (external). The search results a Google Search group found, each website once: what
"Dedup search" keyed, grouped by advert.cafe into one item per key, and the results not keyed yet. Raw phase: no lead
is made, nothing is merged (owner, 2026-12-23).

    SPEC        settings: Country + Search group (Google Search groups)
                outputs:  "deduped" (one item per website / social account / directory page),
                          "not_deduped" (results not keyed yet, and Google redirects until they are resolved)
    tick(sdk, node)   one run. Example: {"deduped": 1210, "not_deduped": 1130, "results": 2282, "added": 40,
                      "removed": 38, "again_in": 60}

"Deduped results" + "Not deduped yet" is at most the group's "Search results" count, less as soon as a site was found
twice. A resolved redirect leaves "Not deduped yet" by itself: it is keyed again and joins its site.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes.search_group_deduped_places import LOOK_AGAIN, OUTPUTS, SOON, chosen_groups
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

SPEC = {
    "key": "ext:search_group_deduped_search",
    "title": "Search group: deduped search (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "The websites a Google Search group found, each once. Makes no lead, merges nothing. Runs outside core.",
    "help": "Works from what \"Dedup search\" saved. Every page of one site counts once, e.g. lutar.hr/en and "
            "lutar.hr/contact.",
    "icon": "search_group_serper_results",
    "has_switch": True,
    "inputs": [],
    "outputs": [
        {"key": "deduped", "label": "Deduped results", "carries": "item",
         "help": "Each website once (every page of it), each social account once, each directory page once."},
        {"key": "not_deduped", "label": "Not deduped yet", "carries": "item",
         "help": "Results Dedup search has not reached yet, and Google redirects: they join once the real link is "
                 "known."},
    ],
    "settings": [
        # filled per client by advert.cafe (core: lib/pipelines/option_sources.py), as Search group: search
        {"key": "country", "label": "Country", "options_from": "search_groups.search.country"},
        {"key": "search_group", "label": "Search group", "options_from": "search_groups.search.group",
         "within": "country", "kind": "search"},
    ],
}


def tick(sdk, node: dict) -> dict:
    settings = node["settings"] or {}
    if not settings.get("search_group") and not settings.get("country"):
        return {"skipped": "no country or search group chosen"}
    answer = sdk.nodes.fill_outputs_with_grouped_serper_results(node["id"], "search", chosen_groups(settings), OUTPUTS)
    # Google redirects wait for Resolve redirects, not for Dedup search: they alone are no reason to look soon
    keyable = answer["not_keyed"] - answer.get("redirects", 0)
    return {**answer, "again_in": SOON if keyable else LOOK_AGAIN}


NODE = ExternalNode(SPEC, tick)
