"""TEMPLATE: copy this file to make a new external pipeline node. It is not in worker.nodes(), so it never runs.

    cp template_node.py <name>.py      then: SPEC key "ext:<name>", the tick, NODE, a line in worker.nodes()

What advert.cafe already does for every external node: you write none of it (learned in the Croatia run, 2026-12-21)

    advert.cafe                                         so the node
    --------------------------------------------------  -----------------------------------------------------------
    runs it when due (dispatcher every minute, and at   only returns "again_in" (seconds, 30..3600): when to look again
    once when a run ends), never two runs of one node   while busy; nothing returned: it waits until made due
    at once (Redis "running" mark), a token per run     (a line in, a setting, the node before it saved new rows)
    a run that ends: card counts recounted live (SSE    sends no events, keeps no timer; the canvas glows by itself
    "pipeline_<id>"), the node feeding it made due      and the giver hands the next batch at once
    made due during its run: stays due                  never loses a "run now" to its own again_in
    any failure (even reading the node): reported,      lets exceptions out; does not catch and swallow
    retried in 60 s (NodeRuntime)
    an input with "skips_searched": "<kind>" never      never decides itself whether a term was searched: zero risk
    gives a term already searched that kind, by anyone  of paying twice; a key per term at a paid service as well
    the card's numbers: its outputs; a job (no          records its own work only ("sent", "done", "failed"): the
    outputs): its recorded terms and the batch at its   card counts nothing it did not do
    input ("17 of 25 done")
    the setting dropdowns (options_from a source in     names the source; advert.cafe fills it per client
    core lib/pipelines/option_sources.py)

Rules: a node reads only its input (sdk.nodes.coming_in / outputs of the node before), writes only its own outputs
and records; a node that spends has "asks_first": True (placed switched off; the owner switches it on). Runs only on
a canvas with saves_outputs on. After a change: restart the worker (it registers the tasks) and register the types
(advertcafe-sdk-python: NodeRuntime(...).register with the nodes/.nodesrc key).
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

#: Seconds until it looks again while there is still work
SOON = 60

SPEC = {
    "key": "ext:template",
    "title": "Template (SDK)",
    "scope": COMMON,        # the pipelines whose toolbox offers it
    "category": categories.SEARCH,          # what it is about: its heading in the toolbox
    "about": "One line in product words: what it does with what comes in.",
    # "asks_first": True,                     # it spends or deletes: placed switched off
    # "has_switch": True,                     # no inputs, and a person may stop it: placed switched on
    "inputs": [{"key": "terms", "label": "Search terms", "accepts": "search_term"}],
    "outputs": [
        {"key": "done", "label": "Search terms done", "carries": "search_term",
         "help": "Which ones are in it, with an example."},
    ],
    "settings": [
        {"key": "per_run", "label": "Per run", "default": "25",
         "options": [{"value": "5", "label": "5 per run"}, {"value": "25", "label": "25 per run"}]},
    ],
}


def tick(sdk, node: dict) -> dict:
    """One run. Returns what it did (shown in the run's log) and "again_in" while there is more."""
    # Only with "asks_first": True: a switch exists. Without it there is no switch, advert.cafe runs the node anyway,
    # and node["enabled"] reads False: checking it would skip every run (Source, 2026-12-21)
    # if not node["enabled"]:
    #     return {"skipped": "switched off"}
    per_run = int(node["settings"].get("per_run") or 25)
    terms = sdk.nodes.coming_in(node["id"], limit=per_run)
    # ... the work, on these terms only ...
    if terms:
        sdk.nodes.record_terms(node["id"], [term["id"] for term in terms], "done")
    return {"done": len(terms), **({"again_in": SOON} if len(terms) == per_run else {})}


NODE = ExternalNode(SPEC, tick)
