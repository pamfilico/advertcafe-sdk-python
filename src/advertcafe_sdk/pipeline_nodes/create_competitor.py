"""Create competitor (SDK) (external): each search result that comes in becomes a competitor, one per website, put at
"Competitors", so the homepage nodes take it from there. It writes to the client's competitors, so it is placed
switched off: a person switches it on.

    SPEC              input "items", output "competitors", setting "status"
    tick(sdk, node)   one run. Example: {"made": 48, "reused": 12, "failed": 3, "waited": 106, "again_in": 60}

    a result that comes in (sdk.serper.competitors_from_results.make)     the card
    --------------------------------------------------------------------  ----------------------------------
    toprentapp.com/it, a website nobody saved yet                          a new competitor: done
    toprentapp.com/pricing, the same website                               that competitor: done
    a website that is a competitor already                                 that one, its status kept: done
    a Facebook, directory or app-store page                                failed: not the company's own website

An item at "Competitors" is the competitor's id with its name and website. "Status" goes to the competitors it makes: "candidate" (found, nobody decided yet) unless another is chosen. It knows no
other node.

The card: results in = waiting + done + failed; "Competitors" is fewer, since several results are one website. The input
cannot "hold only what comes in": its items are results, the output's are competitors.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

#: Results per run, and seconds until it looks again
PER_RUN = 500
SOON = 30
EVERY_MINUTE = 60
DEFAULT_STATUS = "candidate"

SPEC = {
    "key": "ext:create_competitor",
    "title": "Create competitor (SDK)",
    "scope": COMPETITORS,
    "category": categories.COMPETITORS,
    "about": "Saves each search result as a competitor, one per website.",
    "help": "Connect Result score threshold's \"Above threshold\". Two pages of one website, for example "
            "toprentapp.com/it and toprentapp.com/pricing, are one competitor. A website that is a competitor already "
            "is used again and keeps its status. Leads are never touched.",
    "icon": "lead",
    "asks_first": True,
    "inputs": [{"key": "items", "label": "Results", "accepts": "item", "counts_what_it_recorded": True}],
    "outputs": [{"key": "competitors", "label": "Competitors", "carries": "item",
                 "help": "One per website: a new one with the node's status, or the competitor it already was."}],
    "settings": [{"key": "status", "label": "Status of new ones", "default": DEFAULT_STATUS,
                  "options": [{"value": "candidate", "label": "Candidate"}, {"value": "qualified", "label": "Qualified"}]}],
}


def tick(sdk, node: dict) -> dict:
    if not node["enabled"]:
        return {"not_made": "switched off", "again_in": EVERY_MINUTE}
    results = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    if not results:
        return {"made": 0, "reused": 0, "failed": 0, "waited": 0, "again_in": EVERY_MINUTE}
    status = (node["settings"] or {}).get("status") or DEFAULT_STATUS
    made = sdk.serper.competitors_from_results.make(results, status)
    if made["competitors"]:
        sdk.nodes.add_items(node["id"], "competitors", [{"key": key, "data": data} for key, data in made["rows"].items()])
        sdk.nodes.record_items(node["id"], list(made["competitors"]), "done")
    for reason in set(made["refused"].values()):
        sdk.nodes.record_items(node["id"], [key for key, why in made["refused"].items() if why == reason], "failed",
                               reason)
    return {"made": made["made"], "reused": made["reused"], "failed": len(made["refused"]), "waited": len(results),
            "again_in": SOON if len(results) >= PER_RUN else EVERY_MINUTE}


NODE = ExternalNode(SPEC, tick)
