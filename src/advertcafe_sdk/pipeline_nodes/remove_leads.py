"""Remove leads (SDK) (external): every lead that comes in is deleted, except prospect and above (a person picked
them). Raw results are never touched, so the funnel can make the lead again from them. It deletes, so it is placed
switched off: the owner switches it on.

    SPEC              input "leads", outputs "removed" (gone: counted after they are deleted) and "kept"
    tick(sdk, node)   one run. Example: {"removed": 480, "kept": 20, "failed": 0, "waited": 500, "again_in": 30}

    a lead that comes in (advert.cafe does it: sdk.nodes.remove_leads)   the card
    -------------------------------------------------------------------  -------------------------------------
    prospect and above (prospect, contacted, replied …)                  "Kept: prospect and above", left as it is
    anything else                                                         deleted, counted at "Removed"

Connect Score threshold's "below": raise the threshold and the leads that fall under it are removed at the next run.
A removed lead does not come back when the threshold is lowered: it is deleted, so no node gets it again.
Why (owner, 2026-12-26): "everyplace should not become a lead … a node that clears/deletes leads (NOT RAW)".
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Leads per run, and seconds until it looks again while more wait
PER_RUN = 500
SOON = 30
#: Leads keep coming in: it looks again each minute, not at the 1-hour heartbeat
EVERY_MINUTE = 60

SPEC = {
    "key": "ext:remove_leads",
    "title": "Remove leads (SDK)",
    "scope": LEADS,
    "category": categories.LEADS,
    "about": "Deletes the leads that come in, except prospect and above. Raw results stay. Runs outside core.",
    "help": "Connect Score threshold's \"Below\". Example: a lead whose snippet score is under the threshold comes in "
            "and is deleted as a lead; its place stays in the raw results. A lead you marked prospect stays.",
    "icon": "delete",
    "asks_first": True,
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [
        {"key": "removed", "label": "Removed", "carries": "lead", "gone": True,
         "help": "Deleted as leads. Their raw results stay."},
        {"key": "kept", "label": "Kept: prospect and above", "carries": "lead",
         "help": "A person picked them (prospect, contacted, replied …), so they are never deleted here."},
    ],
    "settings": [],
}


def tick(sdk, node: dict) -> dict:
    done = sdk.nodes.remove_leads(node["id"], "removed", "kept", PER_RUN)
    done["again_in"] = SOON if done.get("waited", 0) >= PER_RUN else EVERY_MINUTE
    return done


NODE = ExternalNode(SPEC, tick)
