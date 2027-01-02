"""Homepage score (SDK) (external): each lead that comes in sorted by its homepage score; switched on, the leads without
one are sent to be scored (an AI call that reads the homepage crawlfast saved). Connect Crawled already? → "Homepage,
checked good" and "Whole website, checked good". It costs money, so it asks first: off until someone switches it on.

    SPEC              input "leads", outputs "above", "below", "failed", "other_schema"; settings threshold, schema,
                      rescore
    tick(sdk, node)   one run. Example: {"above": 31, "below": 140, "failed": 2, "other_schema": 0, "waiting": 25,
                      "sent": True, "again_in": 60}

advert.cafe does the work (sdk.nodes.score_homepages): the same score as core's Homepage score, by the same job, so a
lead is never scored twice whichever node asked. A score lands a few minutes after it is sent; the lead moves at the
run after.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Seconds until it looks again: soon while leads wait for their score, else once a minute
SOON = 30
EVERY_MINUTE = 60
#: core's outputs -> this node's output keys (the same names)
OUTPUTS = {key: key for key in ("above", "below", "failed", "other_schema")}

SPEC = {
    "key": "ext:homepage_score",
    "title": "Homepage score (SDK)",
    "scope": LEADS,
    "category": categories.SCORES,
    "about": "Does the homepage look like a business you want? Scores each lead's saved homepage with AI.",
    "help": "Connect Crawled already? → \"Homepage, checked good\" (and \"Whole website, checked good\"). Switched on, "
            "each lead without a homepage score is scored once with the chosen schema, from the homepage crawlfast "
            "saved; the score comes back within minutes.\n\nA lead goes to \"Above threshold\" when its score is at "
            "least the threshold, for example 0.81 with 50%. A lead already scored by Homepage score is not paid for "
            "again.",
    "icon": "homepage",
    "asks_first": True,
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    # The leads dialog: a Details button with crawlfast's record of the website and its saved homepage (core)
    "lead_details_from": "crawlfast.website",
    "outputs": [
        {"key": "above", "label": "Above threshold", "carries": "lead",
         "help": "Scored with the chosen schema, at or above the threshold."},
        {"key": "below", "label": "Below threshold", "carries": "lead",
         "help": "Scored below the threshold (with any schema)."},
        {"key": "failed", "label": "Failed to score", "carries": "lead",
         "help": "The model answered without a score, so it is not asked again by itself."},
        {"key": "other_schema", "label": "Scored with another schema", "carries": "lead",
         "help": "At or above the threshold, but scored with an older schema. Switch Rescore on to score them again "
                 "with the chosen one."},
    ],
    "settings": [
        {"key": "threshold", "label": "Threshold", "default": "50",
         "options": [{"value": str(percent), "label": f"{percent}%"} for percent in range(10, 100, 10)]},
        {"key": "schema", "label": "Schema", "options_from": "signals.lead_homepage.prompts", "default": "latest"},
        {"key": "rescore", "label": "Rescore", "kind": "switch", "default": "off",
         "options": [{"value": "off", "label": "Off"},
                     {"value": "on", "label": "On: score the others again with this schema"}]},
    ],
}


def tick(sdk, node: dict) -> dict:
    done = sdk.nodes.score_homepages(node["id"], OUTPUTS)
    done["again_in"] = SOON if done.get("sent") and done.get("waiting") else EVERY_MINUTE
    return done


NODE = ExternalNode(SPEC, tick)
