"""Mark leads (SDK) (external): every lead that comes in gets the node's status (e.g. "rejected"), and stays a lead:
nothing is deleted, so every node before it keeps its balance. A lead at prospect and above (a person picked it, a
campaign or outreach reached it) is never changed. It writes statuses, so it is placed switched off: the owner
switches it on.

    SPEC              input "leads", outputs "marked" and "kept", setting "status"
    tick(sdk, node)   one run. Example: {"marked": 1258, "kept": 2, "status_set": 500, "status_locked": 2,
                      "failed": 0, "waited": 500, "again_in": 30}

    a lead that comes in (sdk.nodes.sort, then set_status_of_leads_at_output)   the card
    -----------------------------------------------------------------  ------------------------------------------
    prospect and above (prospect, contacted, replied …)                 "Kept: prospect and above", unchanged
    anything else                                                        "Marked", with the node's status

The leads already at "Marked" are relabelled when the status changes, 500 a run. No status chosen: nothing labelled.
Connect Score threshold's "below" with "rejected", to keep the rejected leads for a look later; Remove leads deletes them
once that is decided. Why (owner, 2026-12-26): Remove leads "is breaking mass balance up the line … a mark leads node to
manually mark status instead of deleting them for now".
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Leads per run, and seconds until it looks again while more wait
PER_RUN = 500
SOON = 30
#: Leads keep coming in (Score threshold sorts every minute): it looks again each minute, not at the 1-hour heartbeat.
#: Why (owner, 2026-12-26: "why 4 waiting???"): 4 below-threshold leads waited an hour for its next run
EVERY_MINUTE = 60

SPEC = {
    "key": "ext:mark_leads",
    "title": "Mark leads (SDK)",
    "scope": LEADS,
    "category": categories.LEADS,
    "about": "Gives the leads that come in a status, such as rejected. Deletes nothing. Runs outside core.",
    "help": "Connect Score threshold's \"Below\" and choose \"rejected\": the leads under the threshold are marked rejected "
            "and stay, for a look later. A lead you marked prospect, or one that was contacted, keeps its status.",
    "icon": "label",
    "asks_first": True,
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [
        {"key": "marked", "label": "Marked", "carries": "lead",
         "help": "They have the node's status now (relabelled when you change it)."},
        {"key": "kept", "label": "Kept: prospect and above", "carries": "lead",
         "help": "A person picked them, or outreach reached them (prospect, contacted, replied …): their status stays."},
    ],
    "settings": [{"key": "status", "label": "Status", "options_from": "leads.statuses_a_node_may_set", "default": ""}],
}


#: Prospect and above go to "kept", every other lead to "marked" (advert.cafe compiles it to SQL)
RULES = [{"output": "kept", "when": {"stage": "prospects"}}]


def tick(sdk, node: dict) -> dict:
    if not node["enabled"]:
        return {"not_marked": "switched off", "again_in": EVERY_MINUTE}
    sorted_leads = sdk.nodes.sort(node["id"], RULES, "marked")
    status = (node["settings"] or {}).get("status") or ""
    labelled = sdk.nodes.set_status_of_leads_at_output(node["id"], "marked", status, PER_RUN)
    counts = sorted_leads["counts"]
    return {"marked": counts.get("marked", 0), "kept": counts.get("kept", 0), **labelled,
            "again_in": SOON if labelled["status_set"] >= PER_RUN else EVERY_MINUTE}


NODE = ExternalNode(SPEC, tick)
