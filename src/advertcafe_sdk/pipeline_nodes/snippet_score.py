"""Snippet score (SDK) (external): does Google's title and description look like a business you want? Scores raw
items (deduped places, Clean links' "Own website") with the client's snippet prompt, as core's Snippet score scores
leads. Costs money (the AI service), so it is placed switched off: the owner switches it on.

    SPEC              input "items", outputs "scored" and "failed_to_score", setting "Schema" (the client's prompts)
    tick(sdk, node)   one run. Example: {"scored": 980, "failed_to_score": 2, "failed": 1, "by_rule": 17,
                      "sent": 1000, "on_the_way": 1000, "again_in": 30}

    each run (advert.cafe does it: sdk.nodes.snippet_scores)        the card
    -------------------------------------------------------------  ---------------------------------------
    the answers for what it sent: each scored item at "Scored",     done grows; the item carries
    with "snippet_score" (probability, tier, entity type, prompt)   "snippet_score" to the next node
    in its data; the model would not score it -> "Failed to score"
    then up to 1,000 of what waits sent (at most 3,000 on the way)  on the way
    a URL rule decides it (listing, own site) -> "Scored", no AI    done
    nothing to read, or the model was never reached                 failed (not at an output)
    no AI key, AI paused, switched off by the admin or the client   nothing moves; the run says why

No threshold, as core's (owner, 2026-12-14): a node after it sorts by the score. It looks again in 30 s while anything
is on the way or waits, so the card moves at each run (the canvas recounts when a run reports).
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Items sent per run, and seconds until it looks again while answers are on the way or items wait
PER_RUN = 1000
SOON = 30
OUTPUTS = {"scored": "scored", "failed_to_score": "failed_to_score"}

SPEC = {
    "key": "ext:snippet_score",
    "title": "Snippet score (SDK)",
    "scope": LEADS,
    "category": categories.SCORES,
    "about": "Does Google's title and description look like a business you want? Costs AI. Runs outside core.",
    "help": "Connect Clean links' \"Own website\". Each item is scored once with the chosen schema; the score goes on "
            "with the item. Example: Sub Rosa (subrosa.rent), car leasing in Split, 0.92.",
    "icon": "score",
    "asks_first": True,
    # holds only what is fed into it; its card counts what it recorded (on the way to the AI service, done, failed)
    "inputs": [{"key": "items", "label": "Items", "accepts": "item", "holds_only_what_comes_in": True,
                "counts_what_it_recorded": True}],
    "outputs": [
        {"key": "scored", "label": "Scored", "carries": "item",
         "help": "Scored with the chosen schema, whatever the score: the item carries its \"snippet_score\"."},
        {"key": "failed_to_score", "label": "Failed to score", "carries": "item",
         "help": "The model answered without a score, so it is not asked again by itself."},
    ],
    "settings": [{"key": "schema", "label": "Schema", "options_from": "signals.lead_snippet.prompts",
                  "default": "latest"}],
}


def tick(sdk, node: dict) -> dict:
    done = sdk.nodes.snippet_scores(node["id"], OUTPUTS, PER_RUN)
    if done.get("switched_off") or done.get("not_sent"):
        return done
    if done.get("on_the_way") or done.get("sent") or done.get("by_rule") or done.get("nothing_to_read"):
        done["again_in"] = SOON
    return done


NODE = ExternalNode(SPEC, tick)
