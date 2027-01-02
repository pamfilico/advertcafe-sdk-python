"""Country: deduped results (external). One country's deduped Places places and Search results, joined on their
website and sorted by what tells each apart. Raw phase: no lead is made, nothing is merged (owner, 2026-12-23: "end goal
is to have a node like country cleaned with leads … IT will have pure website for now with the others also coming soon
like facebook only or instagram only").

    SPEC        settings: Country
                outputs:  website, facebook, instagram, other_social, directory, maps_only, not_deduped
    tick(sdk, node)   one run. Example: {"website": 812, "facebook": 140, …, "not_deduped": 1683, "redirects": 1110,
                      "added": 40, "removed": 3, "again_in": 60}

How a search result joins (advert.cafe: lib/serper_results/country_results.py): it joins the ONE place whose website it
is (Maps listing Lutar + lutar.hr/en are one item). A website two or more places share (a chain's branches) stays an
item of its own, and the branches stay theirs.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes.search_group_deduped_places import LOOK_AGAIN, SOON
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

OUTPUTS = {name: name for name in ("website", "facebook", "instagram", "other_social", "directory", "maps_only",
                                   "not_deduped")}

SPEC = {
    "key": "ext:country_deduped_results",
    "title": "Country: deduped results (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "A country's places and search results, each business once, by what it has. Makes no lead. Runs outside "
             "core.",
    "help": "A search result joins the Maps place with the same website, e.g. Lutar on Maps and lutar.hr/en. A website "
            "several places share (a chain's branches) stays apart.",
    "icon": "search_group_serper_results",
    "inputs": [],
    "outputs": [
        {"key": "website", "label": "Website", "carries": "item",
         "help": "Has its own site, e.g. lutar.hr: from Maps, from search, or both."},
        {"key": "facebook", "label": "Facebook only", "carries": "item",
         "help": "A Facebook page and no website found, e.g. facebook.com/fastcar.split."},
        {"key": "instagram", "label": "Instagram only", "carries": "item",
         "help": "An Instagram profile and no website found."},
        {"key": "other_social", "label": "Other social", "carries": "item",
         "help": "TikTok, LinkedIn, YouTube, Linktree … and no website found."},
        {"key": "directory", "label": "Directory pages", "carries": "item",
         "help": "A search result that is a page about it on another site, e.g. TripAdvisor."},
        {"key": "maps_only", "label": "Maps only", "carries": "item",
         "help": "A Maps place with no website, or only a directory page as its website."},
        {"key": "not_deduped", "label": "Not deduped yet", "carries": "item",
         "help": "Results Dedup places or Dedup search have not reached yet, and Google redirects until the real link "
                 "is known."},
    ],
    "settings": [
        {"key": "country", "label": "Country", "options_from": "search_groups.places.country"},
    ],
}


def tick(sdk, node: dict) -> dict:
    if not (node["settings"] or {}).get("country"):
        return {"skipped": "no country chosen"}
    answer = sdk.nodes.deduped_country(node["id"], OUTPUTS)
    # Google redirects wait for Resolve redirects, not for the dedup nodes: they alone are no reason to look soon
    keyable = answer["not_deduped"] - answer.get("redirects", 0)
    return {**answer, "again_in": SOON if keyable else LOOK_AGAIN}


NODE = ExternalNode(SPEC, tick)
