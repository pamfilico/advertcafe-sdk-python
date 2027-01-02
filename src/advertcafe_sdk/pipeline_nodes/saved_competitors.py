"""Saved competitors (external): every competitor the client has that no person rejected, so the ones found before this
pipeline, or added by hand, go through the same steps as the new ones.

    tick(sdk, node)   one run. Example: {"competitors": 124, "again_in": 300}

An item is the competitor's id with its name and website; the same one from Create competitor is the same item, so the
steps after them take it once. One a person rejects leaves at the next run. No input and no cost: no switch.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

LOOK_AGAIN = 300

SPEC = {
    "key": "ext:saved_competitors",
    "title": "Saved competitors (SDK)",
    "scope": COMPETITORS,
    "category": categories.COMPETITORS,
    "about": "Every competitor of this client that no person rejected.",
    "help": "Connect it to Scrape homepage beside Create competitor, so competitors you had before go through the same "
            "steps.",
    "icon": "source",
    "inputs": [],
    "outputs": [{"key": "competitors", "label": "Competitors", "carries": "item"}],
    "settings": [],
}


def tick(sdk, node: dict) -> dict:
    items = list(sdk.competitors.saved())
    sdk.nodes.set_items(node["id"], "competitors", items)
    return {"competitors": len(items), "again_in": LOOK_AGAIN}


NODE = ExternalNode(SPEC, tick)
