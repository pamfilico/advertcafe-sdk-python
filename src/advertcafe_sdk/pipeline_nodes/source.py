"""Source (external): where the leads come from. Its settings choose the search groups (a country, All Google Places /
All Google Search groups of it, or one group, of every kind); advert.cafe saves their leads at "Leads", and the nodes
after it read them from there. The first of core's own nodes rewritten on the SDK (case study, 2026-12-21).

    SPEC        settings: Country + Search group (every kind); output "leads" (leads)
    tick(sdk, node)   one run. Example: {"leads": 12530, "again_in": 600}
    NODE        SPEC + tick, for NodeRuntime

    a run finds                         it does
    ----------------------------------  -------------------------------------------------------------------
    a country and/or a group chosen     their leads at "Leads" (deleted leads and competitors left out)
    nothing chosen                      no leads (nothing chosen is not everything): "Leads" emptied
    a setting changed                   advert.cafe makes it due: the new leads at once

No SQL here (owner decision 11): advert.cafe reads the groups from the node's own saved settings and saves the leads
next to the data, as core's Source does (nodes/source/work.py). It looks again every 10 minutes for leads found since.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Seconds until it looks again for leads found since: core's Source runs at least every 10 minutes too
LOOK_AGAIN = 600

SPEC = {
    "key": "ext:source",
    "title": "Source (SDK)",
    "scope": LEADS,
    "category": categories.LEADS,
    "about": "Where the leads come from. Runs outside core.",
    "icon": "source",
    "inputs": [],
    "outputs": [
        {"key": "leads", "label": "Leads", "carries": "lead",
         "help": "The leads of the chosen search groups, e.g. every lead of Greece's Places groups."},
    ],
    "settings": [
        {"key": "country", "label": "Country", "options_from": "search_groups.any.country"},
        {"key": "search_group", "label": "Search group", "options_from": "search_groups.any.group",
         "within": "country"},
    ],
}


def tick(sdk, node: dict) -> dict:
    # no "enabled" check: a node without asks_first has no switch, advert.cafe runs it (its "enabled" reads False)
    return {**sdk.nodes.source_leads(node["id"], "leads"), "again_in": LOOK_AGAIN}


NODE = ExternalNode(SPEC, tick)
