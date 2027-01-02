"""Dedup search (external). Search results in, nothing out: for each result that comes in, advert.cafe saves the key
of its link (sdk.serper.lead_search.key) — a site's domain, a social account, or a directory page. Raw phase: no lead
is made, nothing is merged. "Search group: deduped search" then counts one item per website.

    SPEC        input "results" (items: Search group: search's "Search results"), no outputs, no settings
    tick(sdk, node)   one run: the keying of Dedup places (dedup_places.key_coming_in on the search table).
                      Example: {"keyed": 1000, "keys": 1000, "no_saved_result": 0, "again_in": 30}

    a link                                  its key
    --------------------------------------  ------------------------------------------------------------------
    the business's own site                 the domain: lutar.hr/en and lutar.hr/contact are one
    a social page                           the account: facebook.com/lutar.rentacar
    a directory or marketplace page         the page itself: two tripadvisor listings stay two
    a Google redirect                       none: it waits, and is keyed again once Resolve redirects has the
                                            real link (owner, 2026-12-23: "redirect ignore because that will
                                            eventually be resolved feeding back into node that will then dedup")

Spends nothing and writes no lead, so it has no switch: it runs once placed.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import dedup_places
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

SPEC = {
    "key": "ext:dedup_search",
    "title": "Dedup search (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "Saves what tells each search result apart: its website, social page or directory page. Makes no lead, "
             "merges nothing. Runs outside core.",
    "help": "Connect Search group: search's \"Search results\". \"Search group: deduped search\" then counts each "
            "website once, e.g. lutar.hr/en and lutar.hr/contact are one.",
    "icon": "unique",
    "inputs": [{"key": "results", "label": "Search results", "accepts": "item"}],
    "outputs": [],
}


def tick(sdk, node: dict) -> dict:
    report = dedup_places.key_coming_in(sdk, node, sdk.serper.lead_search)
    full = report.pop("full")
    return {**report, **({"again_in": dedup_places.SOON} if full else {})}


NODE = ExternalNode(SPEC, tick)
