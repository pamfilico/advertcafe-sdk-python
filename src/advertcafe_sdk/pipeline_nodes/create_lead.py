"""Create lead (SDK) (external): each raw item that comes in (a deduped place, a cleaned link) becomes a lead, put at
"Candidates", so the lead nodes (Snippet score, homepage crawl, …) take it from there. Raw first (owner, 2026-12-25):
the leads table holds what a person picked and what this node makes. It writes leads, so it is placed switched off:
the owner switches it on.

    SPEC              input "items", output "leads" (leads, labelled "Candidates"), setting "status"
    tick(sdk, node)   one run. Example: {"made": 480, "reused": 20, "failed": 0, "waited": 500, "status_set": 500,
                      "status_locked": 3, "again_in": 30}

    an item that comes in (sdk.serper.leads_from_raw_items.make)          the card
    --------------------------------------------------------------------  ------------------------------
    its raw results already link to a live lead (a prospect from before)  that lead at "Candidates": done
    anything else                                                         a new lead at "Candidates": done
    no raw result in it                                                   failed (not at an output)
    hidden or merged leads                                                never reused: a new lead

"Status" (new, candidate, qualified; "candidate" when none is chosen): every lead at its output gets it, the ones it
makes now and all the ones before, 500 a run, so changing the status or connecting the node again relabels them all.
A lead at prospect and above (a person picked it, a campaign or outreach reached it) is never changed. A candidate is
still being checked: a later node may remove it (owner, 2026-12-26).

No merging here: two items are two leads; merging is a later node, at the lead level. It looks again in 30 s while
full runs keep coming, so the card moves at each run.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Items made into leads (and leads labelled) per run, and seconds until it looks again while more wait
PER_RUN = 500
SOON = 30
#: Items keep coming in: it looks again each minute, not at the 1-hour heartbeat (2026-12-26: 81 items waited 25 min)
EVERY_MINUTE = 60
#: The status of its leads when none is chosen: still being checked, a later node may remove it
DEFAULT_STATUS = "candidate"

SPEC = {
    "key": "ext:create_lead",
    "title": "Create lead (SDK)",
    "scope": LEADS,
    "category": categories.LEADS,
    "about": "Makes a lead of each item, a candidate for the lead nodes after it. Runs outside core.",
    "help": "Connect Clean links' \"Own website\" (or any items). Each item becomes one lead, once. Example: Sub Rosa "
            "(subrosa.rent), car leasing in Split, becomes a candidate with its phone, address and website.",
    "icon": "lead",
    "asks_first": True,
    # holds only what is fed into it; its card counts what it recorded (done, failed)
    "inputs": [{"key": "items", "label": "Items", "accepts": "item", "holds_only_what_comes_in": True,
                "counts_what_it_recorded": True}],
    "outputs": [
        {"key": "leads", "label": "Candidates", "carries": "lead",
         "help": "One lead per item, with the node's status (a candidate unless you chose another): a new one, or the "
                 "live lead it already was. A prospect or a contacted lead keeps its own status."},
    ],
    "settings": [{"key": "status", "label": "Status", "options_from": "leads.statuses_a_node_may_set",
                  "default": "candidate"}],
}


def tick(sdk, node: dict) -> dict:
    if not node["enabled"]:
        return {"not_made": "switched off", "again_in": EVERY_MINUTE}
    waiting_items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    made = (sdk.serper.leads_from_raw_items.make(waiting_items) if waiting_items
            else {"leads": {}, "made": 0, "reused": 0, "no_raw_result": []})
    sdk.nodes.add_leads_at_output(node["id"], "leads", list(dict.fromkeys(made["leads"].values())))
    if made["leads"]:
        sdk.nodes.record_items(node["id"], list(made["leads"]), "done")
    if made["no_raw_result"]:
        sdk.nodes.record_items(node["id"], made["no_raw_result"], "failed", "no raw result")
    status = (node["settings"] or {}).get("status") or DEFAULT_STATUS
    labelled = sdk.nodes.set_status_of_leads_at_output(node["id"], "leads", status, PER_RUN)
    full = len(waiting_items) >= PER_RUN or labelled["status_set"] >= PER_RUN
    return {"made": made["made"], "reused": made["reused"], "failed": len(made["no_raw_result"]),
            "waited": len(waiting_items), **labelled, "again_in": SOON if full else EVERY_MINUTE}


NODE = ExternalNode(SPEC, tick)
